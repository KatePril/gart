"""Map regions: every sector gets a polygon on the tactical map, sized by its HP.

Regions are cells of a power diagram (a weighted Voronoi diagram): seeds sit near the
grid cell centers, and the weights are tuned until each region's area is proportional to
the square root of its HP, so strong sectors own visibly more ground. Borders
shared by two regions get the same jagged shape on both sides, so the map reads as
territory rather than a table. Coordinates are in grid cell units (0..cols, 0..rows).
"""

import random
from dataclasses import dataclass

from src.strike.map import TacticalMap

Point = tuple[float, float]

SEED_JITTER = 0.15  # how far a seed may move from its cell center
AREA_POWER = 0.5  # region area grows with HP ** AREA_POWER
FIT_STEPS = 80  # weight tuning iterations
FIT_RATE = 0.6  # how strongly a weight follows its area error per step
JAG_STEPS = (0.25, 0.5, 0.75)  # where extra points sit along an inner border
JAG_AMPLITUDE = 0.12  # sideways shift of those points, as a share of the border length
EPS = 1e-6
DIGITS = 4


@dataclass(frozen=True)
class Region:
    polygon: tuple[Point, ...]
    center: Point

    def to_dict(self) -> dict[str, list]:
        return {"polygon": [list(p) for p in self.polygon], "center": list(self.center)}


def _seeds(tactical_map: TacticalMap, rng: random.Random) -> dict[str, Point]:
    return {
        s.id: (s.x + 0.5 + rng.uniform(-SEED_JITTER, SEED_JITTER),
               s.y + 0.5 + rng.uniform(-SEED_JITTER, SEED_JITTER))
        for s in tactical_map.sectors
    }


def target_areas(tactical_map: TacticalMap) -> dict[str, float]:
    shares = {s.id: s.max_hp**AREA_POWER for s in tactical_map.sectors}
    total = sum(shares.values())
    size = tactical_map.cols * tactical_map.rows
    return {sector_id: size * share / total for sector_id, share in shares.items()}


def fit_weights(
    seeds: dict[str, Point], targets: dict[str, float], cols: int, rows: int
) -> dict[str, float]:
    """Tunes power weights until every region is close to its target area."""
    weights = dict.fromkeys(seeds, 0.0)
    for _ in range(FIT_STEPS):
        for sector_id in seeds:
            cell = power_cell(sector_id, seeds, weights, cols, rows)
            current = area(cell) if len(cell) >= 3 else 0.0
            weights[sector_id] += FIT_RATE * (targets[sector_id] - current)
    return weights


def clip(polygon: list[Point], a: float, b: float, c: float) -> list[Point]:
    """Keeps the part of a convex polygon where a*x + b*y <= c (Sutherland-Hodgman)."""
    result: list[Point] = []
    for i, current in enumerate(polygon):
        previous = polygon[i - 1]
        inside_now = a * current[0] + b * current[1] <= c + EPS
        inside_before = a * previous[0] + b * previous[1] <= c + EPS
        if inside_now != inside_before:
            pv = a * previous[0] + b * previous[1] - c
            cv = a * current[0] + b * current[1] - c
            t = pv / (pv - cv)
            result.append((previous[0] + t * (current[0] - previous[0]),
                           previous[1] + t * (current[1] - previous[1])))
        if inside_now:
            result.append(current)
    return result


def power_cell(
    own: str, seeds: dict[str, Point], weights: dict[str, float], cols: int, rows: int
) -> list[Point]:
    """Points closer to `own` than to any other seed, in power distance |p - s|^2 - w."""
    polygon: list[Point] = [(0.0, 0.0), (float(cols), 0.0), (float(cols), float(rows)),
                            (0.0, float(rows))]
    sx, sy = seeds[own]
    for other, (ox, oy) in seeds.items():
        if other == own:
            continue
        a, b = 2 * (ox - sx), 2 * (oy - sy)
        c = (ox * ox + oy * oy) - (sx * sx + sy * sy) - weights[other] + weights[own]
        polygon = clip(polygon, a, b, c)
    return polygon


def _key(point: Point) -> Point:
    return (round(point[0], DIGITS), round(point[1], DIGITS))


def _on_frame(a: Point, b: Point, cols: int, rows: int) -> bool:
    for value, limit in ((0.0, 0), (cols, 0), (0.0, 1), (rows, 1)):
        if abs(a[limit] - value) < EPS and abs(b[limit] - value) < EPS:
            return True
    return False


def _jag(a: Point, b: Point) -> list[Point]:
    """Points to insert between `a` and `b`, identical for both regions sharing the edge."""
    start, end = sorted((_key(a), _key(b)))
    rng = random.Random(f"{start}|{end}")
    dx, dy = end[0] - start[0], end[1] - start[1]
    points = [
        (start[0] + t * dx + rng.uniform(-1, 1) * JAG_AMPLITUDE * -dy,
         start[1] + t * dy + rng.uniform(-1, 1) * JAG_AMPLITUDE * dx)
        for t in JAG_STEPS
    ]
    return points if (start, end) == (_key(a), _key(b)) else points[::-1]


def roughen(polygon: list[Point], cols: int, rows: int) -> list[Point]:
    result: list[Point] = []
    for i, point in enumerate(polygon):
        result.append(point)
        following = polygon[(i + 1) % len(polygon)]
        if not _on_frame(point, following, cols, rows):
            result.extend(_jag(point, following))
    return result


def centroid(polygon: list[Point]) -> Point:
    area = cx = cy = 0.0
    for i, (x0, y0) in enumerate(polygon):
        x1, y1 = polygon[(i + 1) % len(polygon)]
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    area *= 0.5
    return (cx / (6 * area), cy / (6 * area))


def area(polygon: list[Point]) -> float:
    return abs(sum(
        x0 * y1 - x1 * y0
        for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1], strict=True)
    )) / 2


_CACHE: dict[tuple, dict[str, Region]] = {}


def regions_for(tactical_map: TacticalMap) -> dict[str, Region]:
    """Regions of this layout, built once: they depend only on positions and max HP."""
    key = (tactical_map.cols, tactical_map.rows,
           tuple((s.id, s.x, s.y, s.max_hp) for s in tactical_map.sectors))
    if key not in _CACHE:
        _CACHE[key] = build_regions(tactical_map)
    return _CACHE[key]


def contains(polygon: tuple[Point, ...], point: Point) -> bool:
    """Point-in-polygon by ray casting."""
    px, py = point
    hit = False
    for (x0, y0), (x1, y1) in zip(polygon, polygon[-1:] + polygon[:-1], strict=True):
        if (y0 > py) != (y1 > py) and px < (x1 - x0) * (py - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def region_at(regions: dict[str, Region], point: Point) -> str | None:
    return next((sid for sid, region in regions.items() if contains(region.polygon, point)), None)


def regions_payload(tactical_map: TacticalMap) -> dict[str, object]:
    regions = regions_for(tactical_map)
    return {
        "cols": tactical_map.cols,
        "rows": tactical_map.rows,
        "regions": {sector_id: region.to_dict() for sector_id, region in regions.items()},
    }


def build_regions(tactical_map: TacticalMap, seed: int = 7) -> dict[str, Region]:
    rng = random.Random(seed)
    cols, rows = tactical_map.cols, tactical_map.rows
    seeds = _seeds(tactical_map, rng)
    weights = fit_weights(seeds, target_areas(tactical_map), cols, rows)
    regions = {}
    for sector in tactical_map.sectors:
        cell = power_cell(sector.id, seeds, weights, cols, rows)
        polygon = [_key(p) for p in roughen(cell, cols, rows)]
        regions[sector.id] = Region(tuple(polygon), _key(centroid(cell)))
    return regions
