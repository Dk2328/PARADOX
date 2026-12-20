"""Paired A–E release audit. Replay A from frozen shards, or audit the saved measurements."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

import numpy as np

import benchmark_active as active
import benchmark_paradox as paradox
import benchmark_repair as repair
from app.demonstrations import make_action
from app.dsl import ExecutionError, Program, interpret
from app.intelligence.engine import complexity, discover, evaluate
from app.intelligence.enumeration import READ, binary, constant, offset
from app.intelligence.ml import benchmark as ml, dataset
from app.intelligence.questions import equivalent
from app.models import Building

DOCS = Path(__file__).resolve().parents[1] / "docs"
ARCHIVE = DOCS / "benchmark-suite.json"
SPLITS = ("test", "structure")
METHODS = ("absolute", "delta", "first", "simplicity")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def macro(action, relative):
    """Replay the last edited fields at their absolute value or their recorded delta."""
    fields = set(action.changedProperties)

    def value(key):
        current = getattr(action.after, key)
        if not relative:
            return constant(current) if key in fields else READ[key]
        delta = current - getattr(action.before, key)
        return constant(delta) if key in ("x", "z", "rotation") else offset(READ[key], delta)

    if fields <= {"x", "z"}:
        raw = dict(op="MOVE" if relative else "SET_POSITION", x=value("x"), z=value("z"))
    elif fields == {"rotation"}:
        angle = value("rotation")
        raw = dict(op="ROTATE", value=angle if relative else binary("SUBTRACT", angle, READ["rotation"]))
    else:
        field, = fields
        raw = dict(op="SET_" + field.upper(), value=value(field))
    return Program.model_validate(raw)


def replay_task(raw, labels, trial):
    key = raw["index"]
    require((raw["split"],raw["family"],len(raw["candidates"])) ==
            (trial["split"],trial["family"],trial["size"]), f"Task mismatch at {key}")
    examples = [make_action("update", Building(**a), Building(**b)) for a,b in raw["examples"]]
    probes = [(Building(**a),Building(**b)) for a,b in raw["probes"]]
    require(len(probes)==4 and len(examples)==trial["examples"], f"Input mismatch at {key}")

    # No oracle or probe input enters selection. Use only demonstration consistency
    # from archived labels. All matching candidates tie on the first three scores.
    valid = [i for i,y in enumerate(labels) if dataset.LABELS[y] in ("agreement","spurious")]
    require(len(valid)==trial["verified"], f"Survivor count mismatch at {key}")
    choices = {}
    times = []
    for method in (("absolute","delta") if key%2 else ("delta","absolute")):
        start = perf_counter_ns()
        program = macro(examples[-1], method=="delta")
        accepted = evaluate(program, examples).consistent
        times.append((method,round((perf_counter_ns()-start)/1e6,6)))
        choices[method] = program if accepted else None
    survivors = [Program.model_validate(raw["candidates"][i]) for i in valid]
    choices["first"] = next(iter(survivors),None)
    choices["simplicity"] = min(survivors,key=complexity,default=None)
    row = dict(index=key, macroMs=dict(times), hits={}, exact=[])
    for name, program in choices.items():
        if program is None:
            row["hits"][name] = None
            continue
        if name in ("first","simplicity"):
            require(evaluate(program,examples).consistent,f"Selected program failed demonstrations at {key}")
        count = 0
        for before, expected in probes:
            try:
                count += equivalent(interpret(program,before).after,expected)
            except ExecutionError:
                pass  # A failed execution misses this probe.
        row["hits"][name] = count
        if program.model_dump()==raw["intended"]:
            row["exact"].append(name)
    return row


def replay(data, validation, trials):
    m = dataset.manifest(data)
    require(m["source"]==validation["training"]["source"] and m["seed"]==validation["training"]["seed"],
            "The offline task manifest differs from the model's training provenance.")
    for start in range(0,m["count"],dataset.SHARD):
        with np.load(data/f"tasks-{start:06}.npz",allow_pickle=False) as shard:
            expected = f"{m['source']}-{start}-{start+dataset.SHARD}-{m['seed']}"
            require(str(shard["signature"])==expected,"Incompatible task shard")
            labels, edges = shard["y"],shard["edges"]
            records = shard["records"].tobytes().splitlines()
            for i,s in enumerate(shard["splits"]):
                if s in SPLITS:
                    key = start+i
                    require(key in trials and trials[key]["split"]==s, f"Unexpected held-out task {key}")
                    yield replay_task(json.loads(records[i]),labels[edges[i]:edges[i+1]],trials[key])


def controls():
    """Keep negative controls out of the held-out numerical task denominator."""
    b = Building(id="control",name="Lab",category="Commercial",height=20,width=10,depth=10,
                 x=0,z=0,rotation=0,color="#56789a")
    def edit(**fields):
        return make_action("update",b,Building.model_validate({**b.model_dump(),**fields}))
    output = {}
    for name,action in (("appearance",edit(color="#123456")),("mixed",edit(height=35,width=15))):
        try:
            discover([action],mode="symbolic")
        except ValueError as exc:
            output[name] = str(exc)
        else:
            raise ValueError(f"Unsupported control was accepted: {name}")
    conflict = discover([edit(height=35),edit(height=42)],mode="symbolic")
    require(not conflict.consistent,"Contradictory control produced a solution")
    output["contradiction"] = dict(evaluated=conflict.evaluated, message=conflict.message)
    return output


def summarize_synthesis(rows, trials):
    n = len(rows)
    for row in rows:
        t = trials[row["index"]]
        require((row["hits"]["first"]==4)==t["symbolic"]["generalized"] and
                (row["hits"]["simplicity"]==4)==(t["postRank"]==1),
                f"Independent replay differs from frozen results on {t['index']}")
    result = {"tasks":n, "probes":4*n}
    for name in METHODS:
        hits = [row["hits"][name] for row in rows]
        held = name in ("first","simplicity")
        times = [trials[r["index"]]["symbolic"]["fullMs"] if held else r["macroMs"][name] for r in rows]
        counts = [trials[r["index"]]["size"] if held else 1 for r in rows]
        result[name] = dict(exactTree=sum(name in r["exact"] for r in rows),
                            noMatch=hits.count(None), allProbes=hits.count(4), unresolved=n-hits.count(4),
                            hits=sum(k or 0 for k in hits), evaluations=sum(counts),
                            medianMs=round(median(times),6), meanMs=round(mean(times),6))
    return result


def suite(data=None):
    inputs = {}
    def source(name):
        raw = (DOCS/name).read_bytes()
        inputs[name] = sha256(raw).hexdigest()
        return raw.decode("utf-8-sig")
    a = json.loads(source("phase4-benchmark.json"))
    c = json.loads(source("ml-benchmark.json"))
    v = json.loads(source("ml-validation.json"))
    d = json.loads(source("paradox-benchmark.json"))
    e = json.loads(source("repair-benchmark.json"))
    samples = [json.loads(line) for line in source("ml-benchmark.jsonl").splitlines()]
    trials = {r["index"]:r for r in samples}
    require(len(trials)==len(samples),"Duplicate ML task")
    require(c["modelDigest"]==sha256(ml.MODEL.read_bytes()).hexdigest(),"Changed ML model")
    for split in SPLITS:
        require(ml.summary([r for r in samples if r["split"]==split])==c[split],f"ML summary mismatch on {split}")
    for method in active.METHODS:
        require(active.summarize([r[method] for r in a["trials"]])==a[method],"Active summary mismatch")
    for method in paradox.METHODS:
        rows = [r for r in d["rows"] if r["requested"]==method]
        require(paradox.summarize(rows)==d["allTasks"][method] and
                paradox.summarize([r for r in rows if r["supported"]])==d["commonDomain"][method],
                "Counterexample summary mismatch")
    winners = Counter(r["task"] for r in e["trials"] if r["status"]=="validated")
    shared = {task for task,n in winners.items() if n==len(repair.METHODS)}
    require(len(shared)==e["sharedWins"],"Repair intersection mismatch")
    for method in repair.METHODS:
        rows = [r for r in e["trials"] if r["mode"]==method]
        require(repair.summary(rows,shared)==e["methods"][method],"Repair summary mismatch")
    if data is not None:
        measured = list(replay(data,v,trials))
    else:
        stored = json.loads(ARCHIVE.read_text(encoding="utf-8"))
        require(inputs==stored["sources"],"Source evidence changed. Inspect it before refreshing.")
        measured = stored["A"]["rows"]
    require(Counter(r["index"] for r in measured)==Counter(trials.keys()),"Missing or repeated replay")
    synthesis = {s:summarize_synthesis([r for r in measured if trials[r["index"]]["split"]==s],trials)
                 for s in SPLITS}
    return dict(sources=inputs,A=dict(**synthesis,controls=controls(),rows=measured),
                B={k:val for k,val in a.items() if k!="trials"},
                C=dict(validation=v,heldOut=c), D={k:val for k,val in d.items() if k!="rows"},
                E={k:val for k,val in e.items() if k!="trials"})


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--replay",action="store_true",help="Measure macros and replay predictions from the frozen shards.")
    cli.add_argument("--data",type=Path,default=dataset.ROOT)
    cli.add_argument("--output",type=Path,help="Separate output file for a new measurement.")
    args = cli.parse_args()
    if args.replay and not args.output:
        cli.error("Use --output for a fresh measurement.")
    report = suite(args.data if args.replay else None)
    if not args.replay:
        require(report==json.loads(ARCHIVE.read_text(encoding="utf-8")),"Stored summaries differ")
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open("x",encoding="utf-8") as out:
            json.dump(report,out,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    print("Checked A-E.",len(report["A"]["rows"]),"paired tasks. All-probe successes by split")
    for split in SPLITS:
        print(split,{name:report["A"][split][name]["allProbes"] for name in METHODS})
