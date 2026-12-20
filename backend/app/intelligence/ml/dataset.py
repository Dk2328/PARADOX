"""Offline grouped task shards. The app never imports NumPy to rank programs."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from ..engine import MAX_CANDIDATES, MAX_CHECKS
from ..enumeration import programs
from ..questions import AXES
from . import features, tasks

ROOT = Path(__file__).resolve().parents[3] / "data" / "ml5"
LABELS = ("incorrect", "invalid", "spurious", "agreement")
GOOD = LABELS.index("agreement")
SPLITS = ("train","validation","test","structure")
SHARD = 100


def source_id():
    paths = [Path(mod.__file__) for mod in (tasks,features)]
    parent = paths[0].parents[1]
    paths.extend([Path(__file__), parent/"enumeration.py", parent.parent/"models.py"])
    paths.extend(sorted((parent.parent/"dsl").glob("*.py")))
    return sha256(b"".join(file.read_bytes().replace(b"\r\n",b"\n") for file in paths)).hexdigest()


def pool(actions):
    return list(programs(actions, min(MAX_CANDIDATES, MAX_CHECKS//len(actions))))


def _shard(args):
    folder, start, stop, seed, version = args
    path = folder / f"tasks-{start:06}.npz"
    signature = f"{version}-{start}-{stop}-{seed}"
    if path.is_file():
        with np.load(path, allow_pickle=False) as old:
            if str(old["signature"]) == signature:
                return json.loads(str(old["stats"]))
    x, y, edges, splits, records = [], [], [0], [], []
    counts, families, labels, missing = Counter(), Counter(), Counter(), Counter()
    digests = []
    for index in range(start,stop):
        task = tasks.make_task(index,seed)
        candidates = pool(task.actions)
        inputs = features.matrix(task.actions,candidates)
        codes = [tasks.label(task,c) for c in candidates]
        assert len(inputs)==len(codes)==len(candidates)>0
        x.extend(inputs)
        y.extend(LABELS.index(c) for c in codes)
        edges.append(len(y))
        splits.append(task.split)
        counts[task.split] += 1
        families[task.family] += 1
        labels.update(codes)
        if "agreement" not in codes:
            missing[task.split] += 1
        # Audit records are physically separate from X. No IDs, labels, probes
        # or oracle definitions ever go to the feature extractor.
        examples = [(a.before.model_dump(),a.after.model_dump()) for a in task.actions]
        signature_rows = sorted(tuple(b[k] for b in pair for k in AXES) for pair in examples)
        digest = sha256(json.dumps(signature_rows).encode()).hexdigest()
        digests.append((task.split,digest))
        records.append(json.dumps(dict(index=index, family=task.family, split=task.split,
            examples=examples, intended=task.intended.model_dump(),
            probes=[(b.model_dump(),v.model_dump()) for b,v in zip(task.probes,task.expected,strict=True)],
            candidates=[p.model_dump() for p in candidates]), separators=(",",":")))
    X = np.asarray(x,dtype=np.float32)
    assert X.shape==(len(y),len(features.NAMES)) and np.isfinite(X).all()
    stats = dict(tasks=counts, families=families, labels=labels, missing=missing, digests=digests)
    # A completed shard can be reused after interruption, keyed by source and seed.
    tmp = path.with_suffix(".part.npz")
    np.savez_compressed(tmp,signature=signature,stats=json.dumps(stats),X=X,y=np.asarray(y,dtype=np.uint8),
                        edges=edges,splits=splits,records=np.frombuffer("\n".join(records).encode(),dtype=np.uint8))
    tmp.replace(path)
    return stats


def generate(folder:Path, count:int, seed:int, workers:int):
    if count<100 or count%SHARD or workers<1:
        raise ValueError("Choose a positive multiple of 100 tasks and at least one worker")
    folder.mkdir(parents=True,exist_ok=True)
    version = source_id()
    jobs = [(folder,i,i+SHARD,seed,version) for i in range(0,count,SHARD)]
    stats = {k:Counter() for k in ("tasks","families","labels","missing")}
    groups = {}
    t0 = perf_counter()
    def collect(results):
        for i, result in enumerate(results):
            for key in stats:
                stats[key].update(result[key])
            for split,digest in result["digests"]:
                if groups.setdefault(digest,split)!=split:
                    raise ValueError("Duplicate demonstration group across splits")
            if (i+1)%10==0:
                print(f"{(i+1)*SHARD}/{count} tasks",flush=True)
    if workers==1:
        collect(map(_shard,jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as executor:
            collect(executor.map(_shard,jobs))
    manifest = dict(**stats, count=count, seed=seed, source=version, schema=features.SCHEMA,
                    names=list(features.NAMES), labelOrder=LABELS, distinctGroups=len(groups))
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    print(json.dumps({**stats,"features":len(features.NAMES),"groups":len(groups),
                      "seconds":round(perf_counter()-t0,2)}),flush=True)
    return manifest


def manifest(folder:Path):
    m=json.loads((folder/"manifest.json").read_text(encoding="utf8"))
    if (m["source"]!=source_id() or m["names"]!=list(features.NAMES)
            or m["schema"]!=features.SCHEMA or m["labelOrder"]!=list(LABELS)):
        raise ValueError("Dataset version mismatch. Regenerate before training.")
    return m


def rows(folder:Path, split:str, m:dict):
    if split not in SPLITS:
        raise ValueError(split)
    for start in range(0,m["count"],SHARD):
        with np.load(folder/f"tasks-{start:06}.npz",allow_pickle=False) as data:
            if str(data["signature"])!=f"{m['source']}-{start}-{start+SHARD}-{m['seed']}":
                raise ValueError("Partial or incompatible dataset shard")
            edges, X, y = data["edges"], data["X"], data["y"]
            for i,s in enumerate(data["splits"]):
                if s==split:
                    sl=slice(edges[i],edges[i+1])
                    yield start+i, X[sl], y[sl]


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--tasks",type=int,default=10000)
    cli.add_argument("--workers",type=int,default=4)
    cli.add_argument("--seed",type=int,default=4050)
    cli.add_argument("--out",type=Path,default=ROOT)
    args=cli.parse_args()
    generate(args.out,args.tasks,args.seed,args.workers)
