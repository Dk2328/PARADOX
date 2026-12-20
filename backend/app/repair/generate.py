"""Bounded repair hypotheses. Only replay and validation can establish a repair."""
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import combinations, islice
from math import cos, hypot, isfinite, radians, sin

from pydantic import TypeAdapter, ValidationError

from ..dsl import ExecutionError, Program
from ..dsl.ast import Expr
from ..dsl.evaluator import evaluate
from ..dsl.grammar import MAX_INSTRUCTIONS, MAX_NUMBER, PROPERTIES
from ..paradox.domain import LIMITS
from ..paradox.geometry import Bounds, TOLERANCE, aligned, dot, footprint, measure
from .models import Context, Operation, Option, Policy

_EXPR = TypeAdapter(Expr)
_PROPERTY = {field: op for op,field in PROPERTIES.items()}
_SIZE = ("width","height","depth")


def _constant(value):
    return {"op":"CONSTANT", "value":value}


def _property(field):
    return {"op":_PROPERTY[field]}


def _binary(op, left, right):
    return {"op":op, "left":left, "right":right}


def _allowed(policy: Policy, field: str, ids: tuple[str,...]) -> bool:
    if field in policy.protect:
        return False
    if field in ("x","z"):
        return policy.move and (policy.movable is None or all(i in policy.movable for i in ids))
    return field not in _SIZE or policy.resize


@dataclass(frozen=True)
class Change:
    # A relative change at the violated frame. A translation has both X and Z.
    ids: tuple[str,...]
    field: str
    delta: float
    dz: float = 0

    def axes(self):
        if abs(self.delta)>TOLERANCE:
            yield self.field, self.delta
        if abs(self.dz)>TOLERANCE:
            yield "z", self.dz

    def permitted(self, policy):
        return any(self.axes()) and all(_allowed(policy,k,self.ids) for k,_ in self.axes())


def _projections(a,b,clearance):
    """Translations onto separating axes, including the closest-point normal.

    The projected gap is a sufficient lower bound on true Euclidean clearance.
    The existing oriented-rectangle evaluator checks every resulting candidate.
    """
    delta = b.center[0]-a.center[0], b.center[1]-a.center[1]
    start,end = measure(a,b).line
    axes = [(end[0]-start[0],end[1]-start[1]), a.u,a.v,b.u,b.v,(1,0),(0,1)]
    rows = {}
    for x,z in axes:
        length = hypot(x,z)
        if length<=TOLERANCE:
            continue
        axis = (x/length,z/length)
        if dot(delta,axis)<0:
            axis = (-axis[0],-axis[1])
        deficit = a.radius(axis)+b.radius(axis)+clearance-dot(delta,axis)
        if deficit>TOLERANCE:
            rows[axis] = deficit
            if abs(dot(delta,axis))<TOLERANCE:
                rows[(-axis[0],-axis[1])] = deficit
    yield from sorted(rows.items(),key=lambda row:row[1])


def _coefficient(b,field,axis):
    # Cardinal footprints store world-aligned axes, so use the building's
    # rotation here to retain the width/depth identity even at 90 degrees.
    t = radians(b.rotation)
    local = (cos(t),-sin(t)) if field=="width" else (sin(t),cos(t))
    return abs(dot(local,axis))/2


def _spatial(policy, rule, buildings):
    a = footprint(buildings[0])
    pair = len(buildings)==2
    b = footprint(buildings[1]) if pair else aligned(Bounds(**rule.box.model_dump()))
    clearance = rule.limit if rule.kind=="spacing" else 0
    ids = tuple(item.id for item in buildings)
    for (x,z),gap in _projections(a,b,clearance):
        # Outward rounding avoids a loss of clearance from two six-place
        # projected assignments on oblique axes.
        if abs(x*z)>1e-12:
            gap += 2*TOLERANCE
        moves = [Change((key,),"x",s*gap*x,s*gap*z) for key,s in zip(ids,(-1,1))]
        moves = [c for c in moves if c.permitted(policy)]
        for move in moves:
            yield (move,)
        if len(moves)==2:
            yield tuple(Change(m.ids,"x",m.delta/2,m.dz/2) for m in moves)

        groups = [buildings]
        if pair and not policy.symmetric:
            groups += [[building] for building in buildings]
        for group in groups:
            for field in ("width","depth"):
                k = sum(_coefficient(item,field,(x,z)) for item in group)
                subset = tuple(item.id for item in group)
                if k<=TOLERANCE or not _allowed(policy,field,subset):
                    continue
                reduction = gap/k
                room = min(getattr(item,field)-LIMITS[field][0] for item in group)
                if reduction<=room:
                    yield (Change(subset,field,-reduction),)
                if policy.combined and room>TOLERANCE:
                    partial = min(reduction/2,room)
                    share = 1-partial/reduction
                    for m in moves:
                        yield (Change(subset,field,-partial),Change(m.ids,"x",m.delta*share,m.dz*share))


def _adjustments(ctx, row, rule, state, initial):
    """Derive desired property changes from the actual failing observation."""
    ids = tuple(row.check.ids)
    if rule.kind in ("spacing","noOverlap","restricted"):
        yield from _spatial(ctx.policy,rule,[state[key] for key in ids])
        return
    b,old = state[ids[0]],initial[ids[0]]
    if rule.kind in ("min","max","heightFormula"):
        field = rule.field or "height"
        yield (Change(ids,field,row.check.required-getattr(b,field)),)
    elif rule.kind in ("originalWidth","finalWidth"):
        dx = b.x-old.x
        sign = 1 if dx>=0 else -1
        yield (Change(ids,"x",sign*row.check.required-dx),)
        if rule.kind=="finalWidth" and LIMITS["width"][0]<=abs(dx)<=LIMITS["width"][1]:
            yield (Change(ids,"width",abs(dx)-b.width),)
    elif rule.kind in ("position","district"):
        box = rule.box
        rect = footprint(b)
        offset = []
        for key,low,high,axis in (("x",box.minX,box.maxX,(1,0)),("z",box.minZ,box.maxZ,(0,1))):
            v = getattr(b,key)
            radius = rect.radius(axis) if rule.kind=="district" else 0
            offset.append(min(high-radius,max(low+radius,v))-v)
            if rule.kind=="district":
                excess = radius-min(v-low,high-v)
                for field in ("width","depth"):
                    k = _coefficient(b,field,axis)
                    if excess>TOLERANCE and k>TOLERANCE and excess/k<=getattr(b,field)-LIMITS[field][0]:
                        yield (Change(ids,field,-excess/k),)
        yield (Change(ids,"x",*offset),)
    elif rule.kind in ("preserveDimensions","preservePosition","unchanged"):
        if rule.kind=="preservePosition":
            yield (Change(ids,"x",old.x-b.x,old.z-b.z),)
        else:
            fields = _SIZE if rule.kind=="preserveDimensions" else (rule.field,)
            corrections = [Change(ids,k,getattr(old,k)-getattr(b,k)) for k in fields
                           if k in _PROPERTY and getattr(old,k)!=getattr(b,k)]
            for item in corrections:
                yield (item,)
            if len(corrections)==2 and ctx.policy.combined:
                yield tuple(corrections)


def _orders(ctx):
    """Adjacent first. A fixed block is a barrier, including for longer moves."""
    p = ctx.policy
    if not p.reorder or p.lockOrder:
        return
    blocks = ctx.report.plan.blocks
    n = len(blocks)
    links = {(d.fromIndex,d.toIndex) for d in ctx.report.plan.dependencies if d.properties}
    for span in range(1,n):
        for i in range(n-span):
            j = i+span
            if any(i<=index<=j for index in p.locked):
                continue
            # Disjoint read/write sets commute. Keep intermediate-state
            # permutations available only for stepwise requirements.
            if not any((i,k) in links or (k,j) in links for k in range(i,j+1)) and not any(
                    c.timing=="each" for c in ctx.report.rules):
                continue
            for start,end in ([(i,j)] if span==1 else [(i,j),(j,i)]):
                operations = list(ctx.operations)
                operations.insert(end,operations.pop(start))
                yield Option(strategy="reorder",operations=operations,
                             edits=[f"Move {blocks[start].name} from step {start+1} to {end+1}"])


def _replace(tree,path,value):
    """Copy only the changed AST path. Paths come from tree traversal."""
    if not path:
        return value
    key,*tail = path
    new = tree.copy()
    new[key] = _replace(tree[key],tail,value)
    return new


def _writes(node,field,path=()):
    op = node["op"]
    if op=="IF":
        for child in ("then","otherwise"):
            if node.get(child):
                yield from _writes(node[child],field,path+(child,))
    elif op=="SEQUENCE":
        for i,step in enumerate(node["steps"]):
            yield from _writes(step,field,path+("steps",i))
    elif field in ("x","z") and op in ("MOVE","SET_POSITION"):
        yield path,node,field
    elif (op=="SET_"+field.upper() or (op=="SCALE" and field in _SIZE)
          or (op=="ROTATE" and field=="rotation")):
        yield path,node,"value"


def _invert(node,target,b,path):
    """Solve for one literal at a time by inverting the expression path.

    Other operands are evaluated on the recorded pre-operation building. A
    candidate still needs replay, particularly across branches and rounding.
    """
    if node["op"]=="CONSTANT":
        yield path,node["value"],target
    elif "left" in node:
        for side,other in (("left","right"),("right","left")):
            try:
                v = evaluate(_EXPR.validate_python(node[other]),b)
                if node["op"]=="ADD":
                    goal = target-v
                elif node["op"]=="SUBTRACT":
                    goal = target+v if side=="left" else v-target
                elif node["op"]=="MULTIPLY":
                    goal = target/v
                else:
                    goal = target*v if side=="left" else v/target
            except (ExecutionError,ZeroDivisionError):
                continue
            yield from _invert(node[side],goal,b,path+(side,))


def _path(parts):
    return ".".join(map(str,parts))


def _edit(ctx,index,tree,strategy,description,params=None):
    try:
        program = Program.model_validate(tree)
    except ValidationError:
        return
    operations = list(ctx.operations)
    original = operations[index]
    if original.program==program:
        return
    operations[index] = original.model_copy(update={"program":program})
    yield Option(strategy=strategy,operations=operations,edits=[f"Step {index+1} · {description}"],
                 parameters=params or {})


def _literals(ctx,index,tree,path,node,target,b,params):
    p = ctx.policy
    for location,old,goal in _invert(node,target,b,path):
        name = _path(location)
        param = params.get((index,name))
        if not (p.parameters if param else p.constants):
            continue
        lo,hi = (param.min,param.max) if param else (-MAX_NUMBER,MAX_NUMBER)
        # Try the inferred value first, then nearby bounded alternatives.
        nearest = min(hi,max(lo,goal))
        values = [nearest, (old+nearest)/2, nearest+(nearest-old)/4]
        if param:
            values.extend([lo,hi,(lo+hi)/2])
        for value in dict.fromkeys(values):
            if not isfinite(value) or value==old or not lo<=value<=hi:
                continue
            label = param.name if param else name
            yield from _edit(ctx,index,_replace(tree,location,_constant(value)),
                             "parameter" if param else "constant",f"{label} · {old:g} → {value:g}",
                             {f"{index}.{label}":value} if param else None)


def _expressions(field,goal,b,rule):
    if field=="height" and rule.kind=="heightFormula":
        yield rule.expr.model_dump()
    # Relative movement from a building dimension generalizes beyond the
    # witness. Derive the scale from the trace rather than assuming doubling.
    for key in dict.fromkeys(("width","depth","height") if field in ("x","z") else (field,*_SIZE)):
        base = getattr(b,key)
        if not base:
            continue
        ratio = goal/base
        expr = _property(key)
        yield expr if ratio==1 else _binary("MULTIPLY",expr,_constant(ratio))
        if key!=field:
            yield expr


def _rewrites(ctx,row,rule,state,adjustments,strategy):
    p = ctx.policy
    params = {(param.index,param.path):param for param in ctx.params}
    for group in adjustments:
        if len(group)>1:
            continue
        change, = group
        for field,delta in change.axes():
            for index in reversed(range(row.step)):
                if index in p.locked or (p.protectLearned and index in ctx.learned):
                    continue
                block = ctx.report.plan.blocks[index]
                if field not in block.writes:
                    continue
                original = ctx.operations[index]
                targets = original.ids or ctx.report.targets
                key = next((id for id in change.ids if not targets or id in targets),None)
                if not key:
                    continue
                trace = ctx.report.trace
                previous = trace.frames[index-1].after if index else trace.original
                b = next(item for item in previous if item.id==key)
                tree = original.program.model_dump(mode="json")
                for path,node,operand in _writes(tree,field):
                    op = node["op"]
                    target = getattr(state[key],field)+delta
                    if op in ("MOVE","ROTATE"):
                        target -= getattr(b,field)
                    elif op=="SCALE":
                        target /= getattr(b,field)
                    field_path = path+(operand,)
                    expr = node[operand]
                    if strategy=="numeric":
                        yield from _literals(ctx,index,tree,field_path,expr,target,b,params)
                    elif strategy=="expression":
                        prefix = _path(field_path)
                        if any(i==index and (name==prefix or name.startswith(prefix+".")) for i,name in params):
                            continue
                        for new in _expressions(field,target,b,rule):
                            yield from _edit(ctx,index,_replace(tree,field_path,new),"expression",
                                             f"Derive {field} from building properties")
                    elif rule.kind in ("min","max") and op!="SCALE":
                        # Clamp only an offending operation and retain the
                        # original execution path on compliant inputs.
                        predicted = expr
                        bound = _constant(rule.limit)
                        replacement = bound
                        if op in ("MOVE","ROTATE"):
                            predicted = _binary("ADD",_property(field),expr)
                            replacement = _binary("SUBTRACT",bound,_property(field))
                        comparison = "GREATER_THAN" if rule.kind=="max" else "LESS_THAN"
                        test = _binary(comparison,predicted,bound)
                        if rule.scope.category:
                            test = _binary("AND",{"op":"BUILDING_TYPE_IS","category":rule.scope.category},test)
                        guarded = {"op":"IF","condition":test,"then":{**node,operand:replacement},"otherwise":node}
                        yield from _edit(ctx,index,_replace(tree,path,guarded),"condition",
                                         f"Clamp {field} only beyond {rule.limit:g}")


def _correction(change):
    field = change.field
    if field in ("x","z"):
        tree = {"op":"MOVE","x":_constant(change.delta if field=="x" else 0),
                "z":_constant(change.delta if field=="z" else change.dz)}
    elif field=="rotation":
        tree = {"op":"ROTATE","value":_constant(change.delta)}
    else:
        tree = {"op":"SET_"+field.upper(),
                "value":_binary("ADD",_property(field),_constant(change.delta))}
    return Operation(name="Adjust "+field,ids=list(change.ids),program=Program.model_validate(tree))


def _bound_correction(ctx,rule,initial):
    """A clamp can repair all scoped violations in a city with no source program."""
    field = rule.field
    targets = [b.id for b in initial.values() if rule.scope.matches(b)]
    if not targets or not _allowed(ctx.policy,field,targets):
        return
    value = _constant(rule.limit)
    if field in _SIZE:
        step = {"op":"SET_"+field.upper(),"value":value}
    elif field in ("x","z"):
        step = {"op":"SET_POSITION","x":_property("x"),"z":_property("z"),field:value}
    else:
        step = {"op":"ROTATE","value":_binary("SUBTRACT",value,_property(field))}
    compare = "GREATER_THAN" if rule.kind=="max" else "LESS_THAN"
    predicate = _binary(compare,_property(field),value)
    if rule.scope.category:
        predicate = _binary("AND",{"op":"BUILDING_TYPE_IS","category":rule.scope.category},predicate)
    program = Program.model_validate({"op":"IF","condition":predicate,"then":step})
    correction = Operation(name="Enforce "+rule.name,program=program,ids=rule.scope.ids or None)
    yield Option(strategy="condition",operations=[*ctx.operations,correction],
                 edits=[f"Clamp out-of-range {field} to {rule.limit:g}"])


def _insertions(ctx,rule,state,initial,adjustments):
    if not ctx.policy.insert:
        return
    if ctx.policy.conditions and rule.kind in ("min","max") and len(ctx.operations)<MAX_INSTRUCTIONS:
        yield from _bound_correction(ctx,rule,initial)
    for group in adjustments:
        if len(ctx.operations)+len(group)>MAX_INSTRUCTIONS:
            continue
        kinds = {("move" if c.field in ("x","z") else "resize" if c.field in _SIZE else "insert")
                 for c in group}
        strategy = "combined" if len(kinds)>1 or len(group)>1 and "resize" in kinds else sorted(kinds)[0]
        if strategy=="combined" and not ctx.policy.combined:
            continue
        try:
            steps = [_correction(c) for c in group]
        except ValidationError:
            continue
        descriptions = [f"{', '.join(c.ids)} · "+", ".join(f"{k} {v:+g}" for k,v in c.axes()) for c in group]
        yield Option(strategy=strategy,operations=[*ctx.operations,*steps],edits=descriptions,
                     limitations=["Correction targets specific building IDs."])
        if rule.kind in ("originalWidth","finalWidth") and strategy=="move":
            change, = group
            b = state[change.ids[0]]
            expr = _binary("MULTIPLY",_property("width"),_constant(change.delta/b.width))
            op = Operation(name="Move by width correction",
                           program=Program.model_validate({"op":"MOVE","x":expr,"z":_constant(0)}))
            yield Option(strategy="insert",operations=[*ctx.operations,op],
                         edits=["Append a displacement proportional to the resulting width"])


def _combine(ctx,options):
    """Combine two disjoint body edits. No recursive combination."""
    for a,b in combinations(options,2):
        left = [i for i,x in enumerate(a.operations) if x!=ctx.operations[i]]
        right = [i for i,x in enumerate(b.operations) if x!=ctx.operations[i]]
        if set(left).isdisjoint(right):
            steps = list(a.operations)
            for i in right:
                steps[i] = b.operations[i]
            yield Option(strategy="combined",operations=steps,edits=a.edits+b.edits,
                         parameters=a.parameters|b.parameters)


def generate(ctx: Context) -> Iterator[Option]:
    """Interleave strategies so small budgets see several kinds of hypotheses."""
    trace = ctx.report.trace
    if not trace or ctx.report.status!="confirmed" or not 0<=ctx.index<len(trace.outcomes):
        return
    row = trace.outcomes[ctx.index]
    if row.check.status!="violated" or not row.check.ids:
        return
    rule = next(c for c in ctx.report.rules if c.id==row.ruleId)
    initial = {b.id:b for b in trace.original}
    state = {b.id:b for b in trace.frames[row.step-1].after} if row.step else initial
    p = ctx.policy
    adjustments = [group for group in _adjustments(ctx,row,rule,state,initial)
                   if all(change.permitted(p) for change in group)]
    streams = [_orders(ctx),_insertions(ctx,rule,state,initial,adjustments)]
    for kind,allowed in (("numeric",p.parameters or p.constants),
                         ("expression",p.expressions),("condition",p.conditions)):
        if allowed:
            streams.append(_rewrites(ctx,row,rule,state,adjustments,kind))
    edits,seen = [],set()
    for _ in range(128):
        if not streams:
            break
        for stream in streams.copy():
            option = next(stream,None)
            if not option:
                streams.remove(stream)
                continue
            key = tuple((op.origin,tuple(op.ids or ()),op.program.model_dump_json()) for op in option.operations)
            if key in seen:
                continue
            seen.add(key)
            yield option
            if len(seen)>=256:
                return
            # A conditional clamp can itself be an insertion. Combinations
            # here compare corresponding original bodies, never extra steps.
            if (len(option.operations)==len(ctx.operations) and len(edits)<12 and
                    option.strategy in ("parameter","constant","expression","condition")):
                edits.append(option)
    if p.combined:
        yield from islice(_combine(ctx,edits),min(12,256-len(seen)))
