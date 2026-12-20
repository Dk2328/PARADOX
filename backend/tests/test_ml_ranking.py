from hashlib import sha256
import json
from random import Random

import pytest
from fastapi.testclient import TestClient

from app.demonstrations import make_action
from app.dsl import interpret
from app.generator import default_scene
from app.intelligence import active, engine
from app.intelligence.ml import features, ranker
from app.intelligence.ml.tasks import make_task
from app.main import create_app


@pytest.fixture
def lesson():
    b=default_scene().buildings[0]
    return [make_action("update",b.model_copy(update={"height":n}),b.model_copy(update={"height":2*n}))
            for n in (20.,30.,45.)]


def test_actual_artifact_and_first_verified(lesson,monkeypatch):
    monkeypatch.delenv("PARADOX_MODEL",raising=False)
    monkeypatch.delenv("PARADOX_RANKING",raising=False)
    metadata=ranker.info()
    assert metadata["available"] and metadata["featureCount"]==len(features.NAMES)
    assert metadata["validation"].mrr>0
    saved=[a.model_dump_json() for a in lesson]
    calls=[]
    real=engine.interpret
    def observe(program,b):
        calls.append(sha256(program.model_dump_json().encode()).hexdigest())
        return real(program,b)
    monkeypatch.setattr(engine,"interpret",observe)
    report,stats=engine.search_with_stats(lesson,mode="ml")
    assert stats.mode=="ml" and stats.generated==len(stats.order)==report.evaluated
    assert stats.elapsedMs==sorted(stats.elapsedMs) and stats.totalMs>=stats.elapsedMs[-1]
    assert calls==[key for key in stats.order for _ in lesson]
    first=next(i for i,key in enumerate(stats.order,1) if key in {c.id for c in report.consistent})
    assert stats.firstVerified==first
    learned=next(c for c in report.consistent if c.pseudocode=="SET_HEIGHT(height × 2)")
    unseen=lesson[0].before.model_copy(update={"height":35.})
    assert interpret(learned.program,unseen).after==unseen.model_copy(update={"height":70.})
    assert saved==[a.model_dump_json() for a in lesson]


def test_bad_order_cannot_decide_correctness_or_lose_ambiguity(monkeypatch,lesson):
    initial=lesson[:1]
    reference,original=engine.search_with_stats(initial,mode="symbolic")
    assert len(reference.consistent)>1 and reference.rejected
    matches={c.id for c in reference.consistent}
    def bad_order(model,actions,pool):
        return sorted(range(len(pool)),key=lambda i: original.order[i] in matches)
    monkeypatch.setattr(ranker,"indices",bad_order)
    after,r=engine.search_with_stats(initial,mode="ml")
    assert r.mode=="ml" and r.order[0] not in matches and r.order[-1] in matches
    assert r.firstVerified==len(reference.rejected)+1 and reference==after
    learning=active.begin("test",initial)
    assert learning.survivors==reference.consistent
    assert {cid for g in learning.question.outcomes for cid in g.candidateIds}==matches


@pytest.mark.parametrize("fault",["missing","bad_json","incompatible","bad_tree","feature_error","duplicate_index"])
def test_failure_is_atomic_and_falls_back(monkeypatch,tmp_path,lesson,fault):
    baseline,normal=engine.search_with_stats(lesson,mode="symbolic")
    model=tmp_path/"ranker.json"
    monkeypatch.setenv("PARADOX_MODEL",str(model))
    if fault=="bad_json":
        model.write_text("broken")
    elif fault!="missing":
        body=json.loads(ranker.MODEL.read_bytes())
        if fault=="incompatible":
            body["featureSchema"]="stale"
        if fault=="bad_tree":
            body["trees"]=[[[0,1,0,0,0]]]
        model.write_text(json.dumps(body),encoding="utf8")
        if fault=="feature_error":
            def fail(*args):
                raise ArithmeticError
            monkeypatch.setattr(features,"matrix",fail)
        if fault=="duplicate_index":
            monkeypatch.setattr(ranker,"indices",lambda *args:[0,0])
    actual,trace=engine.search_with_stats(lesson,mode="ml")
    assert actual==baseline
    assert trace.order==normal.order and trace.mode=="symbolic" and trace.reason


def test_both_modes_and_api_isolation(tmp_path,monkeypatch):
    with TestClient(create_app(tmp_path/"ml.db")) as client:
        root="/api/intelligence"
        scene=client.get("/api/scene").json()
        info=client.get(root+"/model").json()
        assert info["available"] and info["sizeBytes"]==ranker.MODEL.stat().st_size
        s=client.post(root+"/sessions",json={}).json()
        first=default_scene().buildings[0]
        a=make_action("update",first,first.model_copy(update={"height":100.}))
        data=json.loads(json.dumps(scene))
        data["demonstrations"].append(a.model_dump(mode="json"))
        data["buildings"][0]=a.after.model_dump()
        payload={"sessionId":s["id"],"demonstrationIds":[a.id],"scene":data}
        def call(mode):
            return client.post(root+"/discover",json={**payload,"mode":mode})
        assert call("invent").status_code==422
        left,right=call("symbolic").json(),call("ml").json()
        assert left.pop("ranking")["mode"]=="symbolic"
        assert right.pop("ranking")["mode"]=="ml" and left==right
        monkeypatch.setenv("PARADOX_RANKING","symbolic")
        assert call("default").json()["ranking"]["mode"]=="symbolic"
        monkeypatch.setenv("PARADOX_MODEL",str(tmp_path/"absent"))
        assert not client.get(root+"/model").json()["available"]
        assert call("ml").json()["ranking"]["mode"]=="symbolic"
        assert client.get("/api/scene").json()==scene


def test_train_and_serve_portable_models(tmp_path):
    np=pytest.importorskip("numpy")
    pytest.importorskip("sklearn")
    from app.intelligence.ml import dataset, train
    meta=dataset.generate(tmp_path,100,37,1)
    x,labels=train.training_set(tmp_path,meta)
    before=x.copy()
    values=next(dataset.rows(tmp_path,"validation",meta))[1]
    for name in ["Logistic Regression","Random Forest","Gradient Boosting"]:
        artifact,predict=train.fit(name,x,labels==dataset.GOOD,dict(seed=37,tasks=70))
        target=tmp_path/(name+".json")
        target.write_bytes(artifact.model_dump_json().encode())
        loaded,size,error=ranker.load(target)
        assert loaded and not error and size==target.stat().st_size
        assert [loaded.score(r) for r in values]==[artifact.score(r) for r in values]
        np.testing.assert_allclose([loaded.score(r) for r in values],predict(values.astype(float)),atol=1e-6)
    np.testing.assert_array_equal(x,before)


def test_paired_benchmark_matches_real_pool(lesson):
    pytest.importorskip("numpy")
    from app.intelligence.ml import benchmark, dataset
    for i in (82,95):
        task=make_task(i)
        candidates=dataset.pool(task.actions)
        raw=[p.model_dump_json() for p in candidates]
        labels=[dataset.LABELS.index(dataset.tasks.label(task,p)) for p in candidates]
        stats=benchmark.trial(i,task,labels,4050)
        assert stats["size"]==len(candidates)
        assert [p.model_dump_json() for p in candidates]==raw
        expected=list(range(len(candidates)))
        Random(f"4050/program/{i}").shuffle(expected)
        assert stats["random"]["first"]==benchmark.dataset_first(labels[n] for n in expected)
        assert stats["symbolic"]["first"]==benchmark.dataset_first(labels)
        assert benchmark.summary([stats])["fullEvaluations"]==len(candidates)
