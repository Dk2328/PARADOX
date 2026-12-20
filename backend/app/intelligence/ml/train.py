"""Train on grouped synthetic data, validate serving order and export numeric JSON."""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
from statistics import median, mean
from time import perf_counter

import numpy as np
import sklearn
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from . import features
from .dataset import GOOD, LABELS, ROOT, manifest, rows, tasks, pool
from .ranker import Artifact, Importance, Metrics, MODEL

REPORT = MODEL.parents[4]/"docs"/"ml-validation.json"
BUDGET = 10


def training_set(folder,m):
    """Keep all positives and up to eight negatives per class per task."""
    blocks,labels=[],[]
    for index,x,y in rows(folder,"train",m):
        rng = np.random.default_rng([m["seed"],index])
        take=[]
        for code in range(len(LABELS)):
            found=np.flatnonzero(y==code)
            if code!=GOOD and len(found)>8:
                found=rng.choice(found,8,replace=False)
            take.extend(found)
        blocks.append(x[take])
        labels.append(y[take])
    return np.vstack(blocks).astype(np.float64),np.concatenate(labels)


def tree_table(tree, scale, forest):
    t=tree.tree_
    result=[]
    for i in range(t.node_count):
        if t.children_left[i]<0:
            values=t.value[i,0]
            leaf=values[1]/values.sum() if forest else values[0]
            result.append((-1,0.,-1,-1,float(leaf*scale)))
        else:
            result.append((int(t.feature[i]),float(t.threshold[i]),
                           int(t.children_left[i]),int(t.children_right[i]),0.))
    return result


def fit(name,x,y,meta):
    seed = meta["seed"]
    options = dict(random_state=seed)
    weights,trees = [],[]
    bias=0.
    if name=="Logistic Regression":
        scaler=StandardScaler().fit(x)
        options.update(alpha=2.,max_iter=400)
        clf=LogisticRegression(**options).fit(scaler.transform(x),y)
        coef=clf.coef_[0]/scaler.scale_
        weights=coef.tolist()
        bias=float(clf.intercept_[0]-coef@scaler.mean_)
        raw=np.abs(clf.coef_[0])
        predict=lambda values:clf.decision_function(scaler.transform(values))
    else:
        forest=name=="Random Forest"
        if forest:
            options.update(n_estimators=24,max_depth=9,min_samples_leaf=4,n_jobs=1)
            clf=RandomForestClassifier(**options).fit(x,y)
            trees=[tree_table(t,1/len(clf.estimators_),True) for t in clf.estimators_]
            predict=lambda values:clf.predict_proba(values)[:,1]
        else:
            options.update(n_estimators=48,max_depth=3,learning_rate=.13,min_samples_leaf=6)
            clf=GradientBoostingClassifier(**options).fit(x,y)
            trees=[tree_table(t,clf.learning_rate,False) for t in clf.estimators_[:,0]]
            bias=float(clf.decision_function(x[:1])[0]-
                       sum(clf.learning_rate*t.predict(x[:1])[0] for t in clf.estimators_[:,0]))
            predict=clf.decision_function
        raw=clf.feature_importances_
    influence=raw/max(float(raw.sum()),1e-18)
    important=[Importance(name=features.NAMES[i],value=float(influence[i]))
               for i in np.argsort(-influence)[:10] if influence[i]>0]
    artifact=Artifact(format="paradox.numeric.v1",featureSchema=features.SCHEMA,
        names=list(features.NAMES),model=name,bias=bias,coefficients=weights,trees=trees,
        trainingTasks=meta["tasks"],trainingRows=len(y),training={**meta,"parameters":options},
        validation=Metrics(),importance=important,preferred="symbolic")
    # Test the same validated representation that will be loaded for inference.
    return Artifact.model_validate_json(artifact.model_dump_json()),predict


def first_hit(labels):
    return next((i for i,v in enumerate(labels,1) if v==GOOD),0)


def metrics(ranks,times):
    return Metrics(top1=mean(int(n==1) for n in ranks),
        top5=mean(int(0<n<=5) for n in ranks),mrr=mean(1/n if n else 0. for n in ranks),
        budgetRecovery=mean(int(0<n<=BUDGET) for n in ranks),rankMs=median(times))


def validate(folder,m,models):
    results={key:([],[]) for key in ["Symbolic",*models]}
    deviations={key:0. for key in models}
    for idx,x,y in rows(folder,"validation",m):
        task=tasks.make_task(idx,m["seed"])
        choices=pool(task.actions)
        results["Symbolic"][0].append(first_hit(y))
        results["Symbolic"][1].append(0.)
        for key,(artifact,predict) in models.items():
            then=perf_counter()
            scores=[artifact.score(row) for row in features.matrix(task.actions,choices)]
            order=sorted(range(len(scores)),key=scores.__getitem__,reverse=True)
            duration=(perf_counter()-then)*1000
            results[key][0].append(first_hit(y[order]))
            results[key][1].append(duration)
            expected=predict(x.astype(np.float64))
            error=float(np.max(np.abs(expected-scores)))
            if not error<1e-6:
                raise ValueError(f"Export disagrees with sklearn on validation task {idx}: {error}")
            deviations[key]=max(error,deviations[key])
    return {k:metrics(*v) for k,v in results.items()},deviations


def utility(metric):
    return metric.mrr + .25*metric.budgetRecovery


def train(folder=ROOT,output=MODEL,report=REPORT):
    m=manifest(folder)
    x,labels=training_set(folder,m)
    y=labels==GOOD
    meta=dict(seed=m["seed"],tasks=m["tasks"]["train"],validationTasks=m["tasks"]["validation"],
              source=m["source"],python=platform.python_version(),sklearn=sklearn.__version__,
              numpy=np.__version__,sampleCounts=dict(Counter(LABELS[c] for c in labels)))
    fitted={}
    timing={}
    with threadpool_limits(limits=1):
        for name in ("Logistic Regression","Random Forest","Gradient Boosting"):
            t0=perf_counter()
            fitted[name]=fit(name,x,y,meta)
            timing[name]=round(perf_counter()-t0,3)
            print(name,"fit and export",timing[name],"s",flush=True)
        scores,errors=validate(folder,m,fitted)
    sizes={}
    for name,(artifact,_) in fitted.items():
        artifact.validation=scores[name]
        sizes[name]=len(artifact.model_dump_json().encode())
    # Fixed before held-out evaluation. Within 0.003 utility, prefer speed then size.
    eligible=[name for name in fitted if sizes[name]<=2*1024**2 and scores[name].rankMs<=25.]
    if not eligible:
        raise RuntimeError("No model met local resource limits")
    best=max(utility(scores[name]) for name in eligible)
    name=min((n for n in eligible if utility(scores[n])>=best-.003),
             key=lambda n:(scores[n].rankMs,sizes[n]))
    selected=fitted[name][0]
    selected.preferred="ml" if utility(scores[name])>utility(scores["Symbolic"]) else "symbolic"
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp=output.with_suffix(".tmp")
    tmp.write_bytes(selected.model_dump_json().encode())
    tmp.replace(output)
    sizes[name]=output.stat().st_size
    stats=dict(selected=name,preferred=selected.preferred,training=meta,fitSeconds=timing,
               validation={k:v.model_dump() for k,v in scores.items()},sizeBytes=sizes,
               exportMaxAbsError=errors,budget=BUDGET)
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(stats,indent=2),encoding="utf8")
    print("Selected",name,scores[name].model_dump(),flush=True)
    return stats


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data",type=Path,default=ROOT)
    cli.add_argument("--output",type=Path,default=MODEL)
    cli.add_argument("--report",type=Path,default=REPORT)
    args=cli.parse_args()
    train(args.data,args.output,args.report)
