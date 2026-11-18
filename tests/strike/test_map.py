import pytest

from src.core.configs import ConfigLoader
from src.strike.config import StrikeConfig
from src.strike.map import TacticalMap


@pytest.fixture(scope="module")
def tactical_map() -> TacticalMap:
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    return TacticalMap.from_config(config)


def test_row_major_order(tactical_map):
    ids = [sector.id for sector in tactical_map.sectors]
    assert ids[:7] == ["x0y0", "x1y0", "x2y0", "x3y0", "x4y0", "x5y0", "x0y1"]


def test_lookup(tactical_map):
    assert tactical_map.sector("x2y0") is tactical_map.at(2, 0)
    assert tactical_map.at(6, 0) is None
    assert tactical_map.at(0, -1) is None


@pytest.mark.parametrize(
    ("x", "y", "count"),
    [(0, 0, 3), (5, 4, 3), (5, 0, 3), (0, 4, 3), (2, 0, 5), (0, 2, 5), (5, 2, 5), (2, 4, 5),
     (2, 2, 8), (3, 1, 8)],
)
def test_neighbor_counts(tactical_map, x, y, count):
    cell = tactical_map.at(x, y)
    neighbors = tactical_map.neighbors(cell)
    assert len(neighbors) == count
    assert cell not in neighbors
    assert all(0 <= n.x < 6 and 0 <= n.y < 5 for n in neighbors)
    assert all(tactical_map.cheb(cell, n) == 1 for n in neighbors)
    order = [(n.y, n.x) for n in neighbors]
    assert order == sorted(order)


@pytest.mark.parametrize("radius", [0, 1, 2, 3])
def test_within_matches_chebyshev(tactical_map, radius):
    for cell in tactical_map.sectors:
        expected = [
            other
            for other in tactical_map.sectors
            if max(abs(other.x - cell.x), abs(other.y - cell.y)) <= radius
        ]
        assert tactical_map.within(cell, radius) == expected


def test_cheb(tactical_map):
    assert tactical_map.cheb(tactical_map.at(0, 0), tactical_map.at(5, 4)) == 5
    assert tactical_map.cheb(tactical_map.at(1, 1), tactical_map.at(1, 1)) == 0
