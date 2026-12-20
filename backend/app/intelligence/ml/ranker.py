"""Dependency-free serving for the three fitted sklearn estimators.

Only numeric weights or forward-only tree tables are loaded. No executable
pickle, training modules, ground truth, or prediction shortcuts are needed.
"""
from array import array
from functools import lru_cache
from math import isfinite
import os
from pathlib import Path
from time import perf_counter
from typing import Literal

from pydantic import Field, model_validator

from ...models import Record
from . import features

MODEL = Path(__file__).with_name("ranker.json")
ModelName = Literal["Logistic Regression","Random Forest","Gradient Boosting"]
Mode = Literal["symbolic","ml"]
RequestMode = Literal["default","symbolic","ml"]


class Metrics(Record):
    top1: float = 0
    top5: float = 0
    mrr: float = 0
    budgetRecovery: float = 0
    rankMs: float = 0


class Importance(Record):
    name: str
    value: float


class Artifact(Record):
    format: Literal["paradox.numeric.v1"]
    featureSchema: str
    names: list[str]
    model: ModelName
    bias: float
    coefficients: list[float]
    trees: list[list[tuple[int,float,int,int,float]]]
    trainingTasks: int = Field(gt=0)
    trainingRows: int = Field(gt=0)
    training: dict
    validation: Metrics
    importance: list[Importance]
    preferred: Mode

    @model_validator(mode="after")
    def compatible(self):
        if self.featureSchema!=features.SCHEMA or tuple(self.names)!=features.NAMES:
            raise ValueError("Incompatible feature schema")
        if self.model=="Logistic Regression":
            if len(self.coefficients)!=len(self.names) or self.trees:
                raise ValueError("Invalid linear model")
        elif not 1<=len(self.trees)<=256 or self.coefficients:
            raise ValueError("Invalid ensemble")
        for tree in self.trees:
            if not tree:
                raise ValueError("Empty tree")
            for i,(key,_,left,right,_) in enumerate(tree):
                if key==-1 and left==right==-1:
                    continue
                if not (0<=key<len(self.names) and i<left<len(tree) and i<right<len(tree)):
                    raise ValueError("Invalid tree branch")
        return self

    def score(self, row):
        # sklearn tree comparisons use float32 even for float64 training arrays.
        x = array("f", row)
        v = self.bias
        if self.coefficients:
            v += sum(a*b for a,b in zip(self.coefficients,x,strict=True))
        for tree in self.trees:
            key,threshold,left,right,leaf = tree[0]
            while key>=0:
                key,threshold,left,right,leaf = tree[left if x[key]<=threshold else right]
            v += leaf
        if not isfinite(v):
            raise ArithmeticError("Nonfinite ranking score")
        return v


@lru_cache(maxsize=2)
def _read(path:Path, stamp:int, size:int):
    if size > 8*1024*1024:
        raise ValueError("Oversized model")
    return Artifact.model_validate_json(path.read_bytes())


def load(path:Path|None=None):
    try:
        path = path or Path(os.environ.get("PARADOX_MODEL",MODEL))
        stat = path.stat()
        return _read(path,stat.st_mtime_ns,stat.st_size), stat.st_size, ""
    except FileNotFoundError:
        return None,0,"Trained model unavailable. Using symbolic search."
    except (OSError,ValueError,TypeError):
        return None,0,"Invalid or incompatible model. Using symbolic search."


def default_mode(model:Artifact|None)->Mode:
    setting = os.getenv("PARADOX_RANKING","default")
    if model is None or setting=="symbolic":
        return "symbolic"
    return "ml" if setting=="ml" else model.preferred


def info():
    model,size,reason=load()
    return dict(available=model is not None,defaultMode=default_mode(model),reason=reason,
                model=model.model if model else "Unavailable",
                featureCount=len(features.NAMES), trainingTasks=model.trainingTasks if model else 0,
                trainingRows=model.trainingRows if model else 0, sizeBytes=size, schema=features.SCHEMA,
                validation=model.validation if model else Metrics(), importance=model.importance if model else [])


class Ranking(Record):
    requested: RequestMode
    mode: Literal["symbolic","ml","random"]
    model: str
    reason: str = ""
    generated: int
    rankMs: float
    totalMs: float = 0
    firstVerified: int | None = None
    order: list[str] = []
    elapsedMs: list[float] = []


def indices(model:Artifact, actions, candidates):
    rows = features.matrix(actions,candidates)
    if len(rows)!=len(candidates):
        raise ValueError("One feature vector required per program")
    scores = [model.score(row) for row in rows]
    return sorted(range(len(candidates)),key=scores.__getitem__,reverse=True)


def prioritize(actions,candidates,requested:RequestMode):
    t0=perf_counter()
    order = list(range(len(candidates)))
    mode, name, reason = "symbolic", "Symbolic", ""
    if requested!="symbolic":
        model,_,reason=load()
        if model and (requested=="ml" or default_mode(model)=="ml"):
            try:
                proposal=indices(model,actions,candidates)
                if sorted(proposal)!=order:
                    raise ValueError("Invalid candidate permutation")
                order, mode, name = proposal, "ml", model.model
            except Exception:
                # Only inference may fail open. Interpreter errors still reject
                # candidates, and symbolic evaluation always sees the full pool.
                reason="Ranking failed. Using symbolic search."
    return order, Ranking(requested=requested,mode=mode,model=name,reason=reason,
                          generated=len(candidates),rankMs=(perf_counter()-t0)*1000)
