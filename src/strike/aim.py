"""Aiming at a region: a mark somewhere inside the target, a sweep window and accuracy.

All coordinates are in grid cell units, the same as the region shapes.
"""

import math
import random

from src.strike.regions import Point, Region, area, contains

MARK_TRIES = 200
MIN_ACCURACY = 0.5  # damage multiplier when the shot lands a region radius or more away


def place_mark(region: Region, rng: random.Random) -> Point:
    """A random point inside the region (its center if sampling keeps missing)."""
    xs = [x for x, _ in region.polygon]
    ys = [y for _, y in region.polygon]
    for _ in range(MARK_TRIES):
        point = (rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)))
        if contains(region.polygon, point):
            return point
    return region.center


Bounds = tuple[tuple[float, float], tuple[float, float]]


def aim_bounds(region: Region, window_cells: float, cols: int, rows: int) -> Bounds:
    """Sweep range of both sliders: the region's box plus a margin, inside the map."""
    margin = max(0.0, (window_cells - 1) / 2)
    xs = [x for x, _ in region.polygon]
    ys = [y for _, y in region.polygon]
    return (
        (max(0.0, min(xs) - margin), min(float(cols), max(xs) + margin)),
        (max(0.0, min(ys) - margin), min(float(rows), max(ys) + margin)),
    )


def impact_point(bounds: Bounds, px: float, py: float) -> Point:
    (x0, x1), (y0, y1) = bounds
    return (x0 + px * (x1 - x0), y0 + py * (y1 - y0))


CRATER_MIN = 0.12  # crater radius in cells for a weak hit
CRATER_MAX = 0.45
CRATER_PER_DAMAGE = 1 / 6000


def crater_radius(damage: float) -> float:
    return min(CRATER_MAX, CRATER_MIN + damage * CRATER_PER_DAMAGE)


def accuracy(region: Region, mark: Point, point: Point, minimum: float = MIN_ACCURACY) -> float:
    """1.0 on the mark, falling linearly to `minimum` one region radius away."""
    radius = math.sqrt(area(list(region.polygon)) / math.pi)
    distance = math.dist(mark, point)
    return max(minimum, 1.0 - (1.0 - minimum) * distance / radius)
