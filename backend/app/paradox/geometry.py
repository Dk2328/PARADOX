"""World-space X/Z rectangles, closest points and convex intersection."""
from dataclasses import dataclass
from math import cos, dist, radians, sin

from ..models import Building

Point = tuple[float, float]
TOLERANCE = 1e-6


@dataclass(frozen=True, slots=True)
class Bounds:
    minX: float
    maxX: float
    minZ: float
    maxZ: float


@dataclass(frozen=True, slots=True)
class Rect:
    center: Point
    # Orthogonal unit axes of the rectangle and half-lengths in those axes.
    u: Point
    v: Point
    w: float
    d: float
    points: tuple[Point, ...]
    bounds: Bounds

    def closest(self, point: Point) -> Point:
        x, z = self.center
        dx, dz = point[0] - x, point[1] - z
        ux, uz = self.u
        vx, vz = self.v
        a = max(-self.w, min(self.w, dx * ux + dz * uz))
        b = max(-self.d, min(self.d, dx * vx + dz * vz))
        return x + a * ux + b * vx, z + a * uz + b * vz

    def radius(self, axis: Point) -> float:
        return self.w * abs(dot(self.u, axis)) + self.d * abs(dot(self.v, axis))


def dot(p: Point, q: Point) -> float:
    return p[0] * q[0] + p[1] * q[1]


def aligned(box: Bounds) -> Rect:
    x1, x2, z1, z2 = box.minX, box.maxX, box.minZ, box.maxZ
    return Rect(((x1+x2)/2, (z1+z2)/2), (1, 0), (0, 1), (x2-x1)/2, (z2-z1)/2,
                ((x1,z1), (x2,z1), (x2,z2), (x1,z2)), box)


def footprint(b: Building) -> Rect:
    # Three.js makeRotationY: (x,z) maps to (x cos + z sin, -x sin + z cos).
    # Preserve exact cardinal extents at touching edges.
    w, d = b.width / 2, b.depth / 2
    if b.rotation % 90 == 0:
        if b.rotation % 180:
            w, d = d, w
        return aligned(Bounds(b.x-w, b.x+w, b.z-d, b.z+d))
    a = radians(b.rotation)
    c, s = cos(a), sin(a)
    points = tuple((b.x + x*c + z*s, b.z - x*s + z*c)
                   for x,z in ((-w,-d), (w,-d), (w,d), (-w,d)))
    xs, zs = zip(*points)
    return Rect((b.x,b.z), (c,-s), (s,c), w, d, points, Bounds(min(xs), max(xs), min(zs), max(zs)))


@dataclass(frozen=True, slots=True)
class Measurement:
    distance: float
    penetration: float
    line: tuple[Point, Point]
    polygon: tuple[Point, ...] = ()

    @property
    def relation(self) -> str:
        if self.distance > TOLERANCE:
            return "separated"
        return "overlapping" if self.penetration > TOLERANCE else "touching"


def clip(points: tuple[Point, ...], axis: Point, limit: float) -> tuple[Point, ...]:
    """Intersect a convex polygon with dot(p, axis) <= limit."""
    if not points:
        return ()
    previous = points[-1]
    a = dot(previous, axis) - limit
    output = []
    for point in points:
        b = dot(point, axis) - limit
        if a * b < 0:
            t = a / (a - b)
            output.append((previous[0] + (point[0]-previous[0])*t,
                           previous[1] + (point[1]-previous[1])*t))
        if b <= 0:
            output.append(point)
        previous, a = point, b
    return tuple(output)


def _intersection(a: Rect, b: Rect) -> tuple[Point, ...]:
    result = a.points
    for axis, half in ((b.u, b.w), (b.v, b.d)):
        mid = dot(b.center, axis)
        result = clip(result, axis, mid + half)
        result = clip(result, (-axis[0], -axis[1]), half - mid)
    return result


def _segment(a1: float, a2: float, b1: float, b2: float) -> tuple[float, float]:
    if a2 < b1:
        return a2, b1
    if b2 < a1:
        return a1, b2
    midpoint = (max(a1,b1) + min(a2,b2)) / 2
    return midpoint, midpoint


def _cardinal(a: Bounds, b: Bounds) -> Measurement:
    xa, xb = _segment(a.minX, a.maxX, b.minX, b.maxX)
    za, zb = _segment(a.minZ, a.maxZ, b.minZ, b.maxZ)
    line = ((xa,za), (xb,zb))
    depth = min(a.maxX-b.minX, b.maxX-a.minX, a.maxZ-b.minZ, b.maxZ-a.minZ)
    if depth <= 0:
        return Measurement(dist(*line), 0, line)
    intersection = Bounds(max(a.minX,b.minX), min(a.maxX,b.maxX),
                          max(a.minZ,b.minZ), min(a.maxZ,b.maxZ))
    return Measurement(0, depth, line, aligned(intersection).points)


def measure(a: Rect, b: Rect) -> Measurement:
    """SAT gives penetration depth. Closest point pairs give Euclidean clearance."""
    if a.u == b.u == (1,0):
        return _cardinal(a.bounds, b.bounds)
    delta = (a.center[0]-b.center[0], a.center[1]-b.center[1])
    # The minimum translation also handles a rectangle wholly inside the other.
    depth = min(a.radius(n) + b.radius(n) - abs(dot(delta,n)) for n in (a.u,a.v,b.u,b.v))
    if depth > 0:
        polygon = _intersection(a, b)
        if polygon:
            xs, zs = zip(*polygon)
            common = sum(xs)/len(polygon), sum(zs)/len(polygon)
            return Measurement(0, depth, (common,common), polygon)
    # For disjoint convex rectangles there is a closest vertex/edge pair.
    pairs = [(point, b.closest(point)) for point in a.points]
    pairs.extend((a.closest(point), point) for point in b.points)
    line = min(pairs, key=lambda pair: dist(*pair))
    return Measurement(dist(*line), 0, line)


def excess(rect: Rect, bounds: Bounds) -> tuple[float, tuple[Point, ...], tuple[Point, ...]]:
    """Largest per-axis boundary excursion and the footprint beyond that edge."""
    b = rect.bounds
    outside, axis, limit = max(
        (bounds.minX-b.minX, (-1,0), -bounds.minX),
        (b.maxX-bounds.maxX, (1,0), bounds.maxX),
        (bounds.minZ-b.minZ, (0,-1), -bounds.minZ),
        (b.maxZ-bounds.maxZ, (0,1), bounds.maxZ),
    )
    if outside <= 0:
        return 0, (), ()
    furthest = max(rect.points, key=lambda p: dot(p, axis))
    boundary = furthest[0]-outside*axis[0], furthest[1]-outside*axis[1]
    polygon = clip(rect.points, (-axis[0],-axis[1]), -limit)
    return outside, (boundary,furthest), polygon
