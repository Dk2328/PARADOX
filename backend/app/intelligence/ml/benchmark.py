"""Paired held-out evaluation. Profiling always runs the live search engine."""
import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random
from statistics import mean, median
from hashlib import sha256

from ..engine import search_with_stats
from . import dataset
from .dataset import GOOD, LABELS
from .ranker import load, MODEL

REPORT = MODEL.parents[4]/"docs"/"ml-benchmark.json"
METHODS = ("symbolic","random","ml")
BUDGET = 10


def trial(index, task, labels, seed):
    """All arms see the same task, tree order prior to ranking and verification budget."""
    sample=dict(index=index,split=task.split,family=task.family,examples=len(task.actions),size=len(labels))
    # Only the benchmark evaluator sees the hidden probe labels. They never
    # enter search_with_stats. Rotate order to reduce warm-cache timing bias.
    order=list(METHODS)
    Random(f"{index}/run/{seed}").shuffle(order)
    pool=dataset.pool(task.actions)
    ids=[sha256(p.model_dump_json().encode()).hexdigest() for p in pool]
    expected=dict(zip(ids,labels,strict=True))
    assert len(expected)==len(labels)
    sample["agreeing"]=sum(int(y==GOOD) for y in labels)
    sample["verified"]=sum(int(y in (GOOD,LABELS.index("spurious"))) for y in labels)
    for method in order:
        rng=Random(f"{seed}/program/{index}") if method=="random" else None
        result,trace=search_with_stats(task.actions,mode="ml" if method=="ml" else "symbolic",
                                       benchmark_rng=rng)
        assert trace.mode==method,trace.reason
        assert result.evaluated==len(expected)==len(trace.order) and set(trace.order)==set(ids)
        if method=="symbolic":
            assert ids==trace.order
        assert {c.id for c in result.consistent}=={key for key,y in expected.items()
                                                  if y in (GOOD,LABELS.index("spurious"))}
        if "postRank" not in sample:
            sample["postRank"]=dataset_first(expected[c.id] for c in result.consistent+result.rejected)
        else:
            assert sample["postRank"]==dataset_first(expected[c.id] for c in result.consistent+result.rejected)
        first=dataset_first(expected[key] for key in trace.order)
        # Generalization of the first demonstration-consistent result is a
        # separate metric from presence of ANY correct rule in the prefix.
        hit=trace.firstVerified
        sample[method]=dict(first=first,firstVerified=hit,
            generalized=bool(hit and expected[trace.order[hit-1]]==GOOD),
            rankMs=trace.rankMs,fullMs=trace.totalMs,
            hitMs=trace.elapsedMs[first-1] if first else None)
    return sample


def dataset_first(labels):
    return next((i for i,v in enumerate(labels,1) if v==GOOD),0)


def summary(samples):
    n=len(samples)
    result=dict(tasks=n,fullEvaluations=sum(t["size"] for t in samples),
        unrecovered=sum(t["agreeing"]==0 for t in samples),
        ambiguous=sum(t["verified"]>1 for t in samples),
        empty=sum(t["verified"]==0 for t in samples),
        families=dict(Counter(t["family"] for t in samples)))
    # The original symbolic presentation rank is available only at the end.
    for name in (*METHODS,"postRank"):
        ranks=[t[name] if name=="postRank" else t[name]["first"] for t in samples]
        row=dict(top1=sum(k==1 for k in ranks),top5=sum(0<k<=5 for k in ranks),
                 mrr=mean(1/k if k else 0. for k in ranks),recoveredAt10=sum(0<k<=BUDGET for k in ranks))
        if name!="postRank":
            hits=[k for k in ranks if k]
            row.update(meanEvaluations=mean(hits) if hits else None,
                       medianEvaluations=median(hits) if hits else None,
                       firstVerifiedGeneralized=sum(t[name]["generalized"] for t in samples),
                       unresolvedAt10=n-row["recoveredAt10"],
                       prefixEvaluations=sum(t[name]["first"] or t["size"] for t in samples))
            for metric in ("rankMs","hitMs","fullMs"):
                times=[t[name][metric] for t in samples if t[name][metric] is not None]
                row[metric]=dict(mean=mean(times),median=median(times)) if times else None
        result[name]=row
    return result


def benchmark(folder,output):
    m=dataset.manifest(folder)
    model,size,error=load()
    if not model or model.training["source"]!=m["source"] or model.training["seed"]!=m["seed"]:
        raise ValueError(error or "Use the model trained on this dataset version and seed")
    stats=dict(seed=m["seed"],model=model.model,modelBytes=size,budget=BUDGET,
               modelDigest=sha256(model.model_dump_json().encode()).hexdigest())
    raw=[]
    for split in ("test","structure"):
        samples=[]
        for index,_,labels in dataset.rows(folder,split,m):
            task=dataset.tasks.make_task(index,m["seed"])
            assert task.split==split
            samples.append(trial(index,task,labels,m["seed"]))
            if len(samples)%200==0:
                print(split,len(samples),flush=True)
        stats[split]=summary(samples)
        raw.extend(samples)
    output.parent.mkdir(exist_ok=True,parents=True)
    output.write_text(json.dumps(stats,indent=2),encoding="utf8")
    output.with_suffix(".jsonl").write_text("".join(json.dumps(row)+"\n" for row in raw),encoding="utf8")
    print("Benchmark saved to",output)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data",type=Path,default=dataset.ROOT)
    cli.add_argument("--output",type=Path,default=REPORT)
    args=cli.parse_args()
    benchmark(args.data,args.output)
