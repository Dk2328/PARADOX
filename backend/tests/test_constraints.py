"""Independent numerical and spatial checks for the Constraint Laboratory."""
from math import cos, dist, isclose, radians, sin, sqrt

import pytest
from pydantic import ValidationError

from app.generator import default_scene
from app.models import Building
from app.paradox.constraints import Box, Constraint, Draft, PairLimit, Scope, evaluate, reads
from app.paradox.geometry import footprint, measure

BOX = {"minX":-15, "maxX":15, "minZ":-15, "maxZ":15}


def building(id="A", **changes):
    base = dict(id=id, name="Original", height=40, width=20, depth=20, x=0, z=0,
                rotation=0, category="Commercial", color="#abcd56")
    return Building(**(base | changes))


def rule(kind, **params):
    return Constraint(id="requirement", version=1, createdAt="2026-12-16T00:00:00Z",
                      name="Example", kind=kind, **params)


def area(poly):
    return abs(sum(x*v-u*z for (x,z),(u,v) in zip(poly,poly[1:]+poly[:1]))) / 2


def test_maximum_height_boundary_per_building_and_immutability():
    bs = [building("A",height=40),building("B",height=80),building("C",height=60)]
    encoded = [b.model_dump_json() for b in bs]
    checks = evaluate(rule("max",field="height",limit=60), bs, bs[::-1])
    assert [(ch.ids,ch.status,ch.actual,ch.required,ch.magnitude) for ch in checks] == [
        (["A"],"satisfied",40,60,0),(["B"],"violated",80,60,20),(["C"],"satisfied",60,60,0)]
    assert [b.model_dump_json() for b in bs] == encoded
    for field in ("width","height","depth","x","z","rotation"):
        value = getattr(bs[0],field)
        below = evaluate(rule("min",field=field,limit=value+1),bs,bs)[0]
        assert below.status=="violated" and below.magnitude==1
        assert evaluate(rule("max",field=field,limit=value-0.0000005),bs,bs)[0].status=="satisfied"


def test_spacing_touching_overlap_and_distance_endpoints():
    a = building()
    for x, gap, expected, status, relation in (
        (22,2,3,"violated","separated"), (25,5,0,"satisfied","separated"),
        (20,0,5,"violated","touching"), (17,0,5,"violated","overlapping"),
    ):
        pair = [a, building("B",x=x)]
        check, = evaluate(rule("spacing",limit=5),pair,pair)
        assert (check.status,check.required,check.actual,check.magnitude)==(status,5,gap,expected)
        assert check.relation==relation and dist(*check.line)==gap
        overlap, = evaluate(rule("noOverlap"),pair,pair)
        assert overlap.status == ("violated" if x<20 else "satisfied")
        assert overlap.magnitude==max(0,20-x)
        assert area(overlap.polygon)==max(0,20-x)*20
    diag = [a,building("B",x=23,z=24)]
    result, = evaluate(rule("spacing",limit=5),diag,diag)
    assert result.status=="satisfied" and result.actual==5
    assert result.line == [(10,10),(13,14)]
    contained = [a,building("B",width=8,depth=6)]
    result, = evaluate(rule("noOverlap"),contained,contained)
    assert result.magnitude==13 and area(result.polygon)==48


def test_flagship_two_building_expansion():
    before = [building(),building("B",x=30)]
    after = [b.model_copy(update={"width":30.0}) for b in before]
    c = rule("spacing",limit=5)
    assert evaluate(c,before,before)[0].actual==10
    check, = evaluate(c,before,after)
    assert check.status=="violated" and check.magnitude==5
    assert check.actual==0 and check.relation=="touching"
    assert check.line==[(15,0),(15,0)]
    assert all(s.status=="satisfied" for s in evaluate(rule("preservePosition"),before,after))


def test_rotation_convention_clipping_and_clearance():
    tilted = footprint(building(width=20,depth=8,rotation=30))
    c,s = cos(radians(30)),sin(radians(30))
    assert tilted.points[2]==pytest.approx((10*c+4*s,-10*s+4*c))
    assert tilted.bounds.maxX==pytest.approx(10*c+4*s)
    assert tilted.bounds.maxZ==pytest.approx(10*s+4*c)
    cardinal = footprint(building(width=20,depth=8,rotation=-90))
    assert (cardinal.bounds.maxX,cardinal.bounds.maxZ)==(4,10)
    a = footprint(building())
    b = footprint(building("B",rotation=45))
    overlap = measure(a,b)
    assert len(overlap.polygon)==8
    assert area(overlap.polygon)==pytest.approx(2*(sqrt(2)-1)*400)
    assert overlap.penetration==pytest.approx(10+10*sqrt(2))
    for dx in (20,23,15):
        second = footprint(building("B",width=20,depth=8,x=dx*c,z=-dx*s,rotation=30))
        metrics = measure(tilted,second)
        assert metrics.distance==pytest.approx(max(0,dx-20))
        assert metrics.penetration==pytest.approx(max(0,20-dx))
        assert area(metrics.polygon)==pytest.approx(8*max(0,20-dx),abs=1e-9)
        assert dist(*metrics.line)==pytest.approx(metrics.distance)


def test_oriented_separation_with_overlapping_bounding_boxes():
    a,b = [footprint(building(id, width=24, depth=6, x=d/sqrt(2), z=d/sqrt(2), rotation=45))
           for id,d in (("A",0),("B",8))]
    assert a.bounds.maxX > b.bounds.minX and a.bounds.maxZ > b.bounds.minZ
    result = measure(a,b)
    assert isclose(result.distance,2) and result.relation=="separated"
    assert isclose(measure(b,a).distance,2)
    # Nonparallel edge-to-vertex distance, with closest point inside an edge.
    gap = measure(footprint(building()),footprint(building("B",x=32,z=3,rotation=45)))
    assert gap.distance==pytest.approx(32-10-10*sqrt(2))
    assert gap.line[0]==pytest.approx((10,3))


def test_district_excess_center_and_restricted_region_are_distinct():
    near = [building(x=7)]
    assert evaluate(rule("position",box=BOX),near,near)[0].status=="satisfied"
    outside, = evaluate(rule("district",box=BOX),near,near)
    assert outside.status=="violated" and outside.magnitude==2
    assert area(outside.polygon)==40 and dist(*outside.line)==2
    tilted = [building(x=5,rotation=45)]
    excess, = evaluate(rule("district",box=BOX),tilted,tilted)
    assert excess.magnitude==pytest.approx(5+10*sqrt(2)-15)
    assert len(excess.polygon)==3 and min(x for x,z in excess.polygon)==15
    for x in (25,26,20):
        source = [building(x=x)]
        restricted, = evaluate(rule("restricted",box=BOX),source,source)
        assert restricted.status==("violated" if x<25 else "satisfied")
        assert area(restricted.polygon)==20*max(25-x,0)
        assert evaluate(rule("position",box=BOX),source,source)[0].magnitude==x-15


def test_scoped_pairs_are_unique_include_outsiders_and_respect_budget():
    inputs = [building("A"), building("B",category="Residential"),
              building("C",category="Residential"), building("D")]
    c = rule("spacing",limit=1,scope={"category":"Residential"})
    assert [check.ids for check in evaluate(c,inputs,inputs,max_pairs=5)] == [
        ["A","B"],["A","C"],["B","C"],["B","D"],["C","D"]]
    assert reads(c)==["category","depth","rotation","width","x","z"]
    with pytest.raises(PairLimit):
        evaluate(c,inputs,inputs,max_pairs=4)
    assert len(evaluate(rule("noOverlap",scope={"ids":["D"]}),inputs,inputs,max_pairs=3))==3
    for requirement in (rule("noOverlap"), rule("max",field="x",limit=0,scope={"ids":["D"]}),
                        rule("preserveCategory",enabled=False)):
        assert evaluate(requirement,inputs[:1],inputs[:1])[0].status=="not_applicable"
    assert evaluate(c,inputs,inputs[:1])[0].status=="invalid"
    assert evaluate(c,[inputs[0]]*2,[inputs[0]]*2)[0].status=="invalid"
    district = default_scene().buildings
    assert len(evaluate(rule("noOverlap"),district,district))==2850


def test_original_snapshots_and_preservation_requirements():
    old = [building(x=10)]
    new = [building(x=30,width=40,depth=25,height=50,category="Skyscraper",rotation=15)]
    for kind in ("preserveDimensions","preservePosition","finalWidth"):
        result, = evaluate(rule(kind),old,new)
        assert result.magnitude==20
    result, = evaluate(rule("preserveCategory",scope={"category":"Commercial"}),old,new)
    assert (result.status,result.actual,result.required)==("violated","Skyscraper","Commercial")
    assert evaluate(rule("unchanged",field="rotation"),old,new)[0].magnitude==15
    assert evaluate(rule("unchanged",field="color"),old,new)[0].status=="satisfied"
    assert evaluate(rule("originalWidth"),old,new)[0].status=="satisfied"
    assert evaluate(rule("finalWidth"),old,[building(width=40,x=-30)])[0].status=="satisfied"


def test_height_formula_reads_original_and_never_executes_source():
    before, after = [building()], [building(height=60,width=45)]
    expr = {"op":"ADD", "left":{"op":"BUILDING_WIDTH"}, "right":{"op":"BUILDING_HEIGHT"}}
    c = rule("heightFormula",expr=expr)
    assert reads(c)==["height","width"]
    assert evaluate(c,before,after)[0].required==60
    assert evaluate(c,before,after)[0].status=="satisfied"
    bad = rule("heightFormula",expr={**expr,"op":"DIVIDE","right":{"op":"CONSTANT","value":0}})
    assert evaluate(bad,before,after)[0].status=="invalid"
    unsupported = c.model_copy(update={"kind":"unknown"})
    assert evaluate(unsupported,before,after)[0].status=="unsupported"
    for _ in range(17):
        expr = {**expr,"left":expr}
    with pytest.raises(ValidationError,match="depth"):
        rule("heightFormula",expr=expr)


def test_strict_schema_rejects_untrusted_operands():
    for invalid in ({"kind":"unknown"}, {"kind":"spacing","limit":-1}, {"kind":"spacing","limit":"3"},
                    {"kind":"min","field":"width","limit":False}, {"kind":"max","field":"color","limit":1},
                    {"kind":"spacing","limit":float("inf")}, {"kind":"unchanged","field":"id"},
                    {"kind":"max","field":"x"}, {"kind":"min","limit":1}, {"kind":"position"},
                    {"kind":"preserveCategory","field":"x"}, {"kind":"originalWidth","enabled":1},
                    {"kind":"heightFormula","expr":"height * 2"}, {"kind":"position","box":{**BOX,"minX":15}},
                    {"kind":"heightFormula","expr":{"op":"EVAL"}}, {"kind":"noOverlap","code":"a"},
                    {"kind":"district","box":{**BOX,"maxZ":float("nan")}}):
        with pytest.raises(ValidationError):
            Draft(name="Invalid",**invalid)
    with pytest.raises(ValidationError):
        Scope(ids=["same","same"])
    with pytest.raises(ValidationError):
        Scope(ids=["A"],category="Commercial")
    assert Box(**BOX).minX==-15
