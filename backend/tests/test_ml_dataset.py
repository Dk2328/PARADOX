"""Offline only. Exercise the 100-task shard format entirely in temporary directories."""

from collections import Counter
from dataclasses import replace
import json

import pytest

np = pytest.importorskip("numpy", reason="Offline dataset tests need requirements-ml.txt")

from app.intelligence.engine import MAX_CANDIDATES, MAX_CHECKS
from app.intelligence.enumeration import programs
from app.intelligence.ml import dataset, features, tasks
from app.intelligence.questions import AXES


SEED = 4050


@pytest.fixture(scope="module")
def pilot(tmp_path_factory):
    folder = tmp_path_factory.mktemp("pilot")
    dataset.generate(folder, count=100, seed=SEED, workers=1)
    return folder


def test_deterministic_fresh_generation_and_resume(pilot, tmp_path, monkeypatch):
    dataset.generate(tmp_path, count=100, seed=SEED, workers=1)
    assert dataset.manifest(tmp_path) == dataset.manifest(pilot)
    with (np.load(pilot / "tasks-000000.npz", allow_pickle=False) as original,
          np.load(tmp_path / "tasks-000000.npz", allow_pickle=False) as fresh):
        assert set(original.files) == set(fresh.files)
        for name in original.files:
            np.testing.assert_array_equal(original[name], fresh[name], strict=True)

    def unexpected_generation(*_):
        pytest.fail("A complete compatible shard should resume without regenerating tasks")

    monkeypatch.setattr(tasks, "make_task", unexpected_generation)
    dataset.generate(tmp_path, count=100, seed=SEED, workers=1)
    assert dataset.manifest(tmp_path) == dataset.manifest(pilot)
    stale = {**dataset.manifest(tmp_path), "seed": SEED + 1}
    with pytest.raises(ValueError, match="incompatible dataset shard"):
        next(dataset.rows(tmp_path, "train", stale))


def test_split_rows_are_complete_disjoint_groups(pilot):
    manifest = dataset.manifest(pilot)
    assert manifest["count"] == manifest["distinctGroups"] == 100
    assert manifest["tasks"] == {"train": 70, "validation": 10, "test": 10, "structure": 10}
    assert manifest["names"] == list(features.NAMES)
    with np.load(pilot / "tasks-000000.npz", allow_pickle=False) as shard:
        edges, x, y = shard["edges"], shard["X"], shard["y"]
        splits = shard["splits"].tolist()
        records = [json.loads(line) for line in shard["records"].tobytes().splitlines()]
    assert len(records) == len(splits) == 100 and len(edges) == 101
    assert edges[0] == 0 and edges[-1] == len(y) == len(x)
    assert np.all(np.diff(edges) > 0) and np.isfinite(x).all()
    seen, fingerprints = set(), set()
    for split in dataset.SPLITS:
        indices = []
        for i, inputs, codes in dataset.rows(pilot, split, manifest):
            assert i not in seen and records[i]["split"] == splits[i] == split
            seen.add(i)
            indices.append(i)
            # Group by numeric before/after pairs regardless of order and IDs.
            fingerprint = tuple(sorted(tuple(b[k] for b in pair for k in AXES)
                                       for pair in records[i]["examples"]))
            assert fingerprint not in fingerprints
            fingerprints.add(fingerprint)
            section = slice(edges[i], edges[i + 1])
            np.testing.assert_array_equal(inputs, x[section], strict=True)
            np.testing.assert_array_equal(codes, y[section], strict=True)
        assert indices == [i for i, name in enumerate(splits) if name == split]
    assert seen == set(range(100))


def test_audit_records_align_with_live_candidates_features_and_labels(pilot):
    manifest = dataset.manifest(pilot)
    assert manifest["labelOrder"] == ["incorrect", "invalid", "spurious", "agreement"]
    labels, missing = Counter(), Counter()
    with np.load(pilot / "tasks-000000.npz", allow_pickle=False) as shard:
        edges, x, y = shard["edges"], shard["X"], shard["y"]
        lines = shard["records"].tobytes().splitlines()
    for i, line in enumerate(lines):
        record = json.loads(line)
        task = tasks.make_task(i, SEED)
        assert record["index"] == task.index and record["family"] == task.family
        assert record["examples"] == [[a.before.model_dump(), a.after.model_dump()] for a in task.actions]
        assert record["intended"] == task.intended.model_dump()
        assert record["probes"] == [[b.model_dump(), v.model_dump()]
                                    for b, v in zip(task.probes, task.expected, strict=True)]
        # Reconstruct from demonstrations alone, without the shard writer's pool helper.
        choices = list(programs(task.actions, min(MAX_CANDIDATES, MAX_CHECKS // len(task.actions))))
        assert record["candidates"] == [c.model_dump() for c in choices]
        section = slice(edges[i], edges[i + 1])
        expected_x = np.asarray(features.matrix(task.actions, choices), dtype=np.float32)
        np.testing.assert_array_equal(x[section], expected_x, strict=True)
        expected = [tasks.label(task, c) for c in choices]
        assert [manifest["labelOrder"][code] for code in y[section]] == expected
        labels.update(expected)
        if "agreement" not in expected:
            missing[task.split] += 1
    assert labels == manifest["labels"] and set(labels) == set(dataset.LABELS)
    assert missing and missing == manifest["missing"]


def test_generation_rejects_reordered_evidence_across_splits(tmp_path, monkeypatch):
    generate_task = tasks.make_task
    source = generate_task(1, SEED)
    assert source.split == "train" and len(source.actions) > 1

    def repeated(index, seed):
        if index == 70:
            return replace(source, index=index, split="validation", actions=list(reversed(source.actions)))
        return generate_task(index, seed)

    monkeypatch.setattr(tasks, "make_task", repeated)
    with pytest.raises(ValueError, match="Duplicate demonstration group across splits"):
        dataset.generate(tmp_path, count=100, seed=SEED, workers=1)
    assert not (tmp_path / "manifest.json").exists()
