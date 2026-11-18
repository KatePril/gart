import pytest

from src.core.configs import ConfigLoader
from src.strike import interception
from src.strike.config import StrikeConfig
from src.strike.flight import distance_to_path, edge_cells, flight_paths, launch_origins, line
from src.strike.map import TacticalMap


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


@pytest.fixture
def tactical_map(config) -> TacticalMap:
    return TacticalMap.from_config(config)


def destroy(tactical_map, *ids):
    for sector_id in ids:
        sector = tactical_map.sector(sector_id)
        sector.hp, sector.destroyed = 0.0, True


@pytest.mark.parametrize(
    ("start", "end", "cells"),
    [
        ((0, 0), (0, 0), [(0, 0)]),
        ((0, 0), (3, 0), [(0, 0), (1, 0), (2, 0), (3, 0)]),
        ((2, 4), (2, 2), [(2, 4), (2, 3), (2, 2)]),
        ((0, 0), (2, 2), [(0, 0), (1, 1), (2, 2)]),
        ((0, 0), (3, 1), [(0, 0), (1, 0), (2, 1), (3, 1)]),
    ],
)
def test_line(start, end, cells):
    assert line(start, end) == cells


def test_edge_cells_ring_the_map(tactical_map):
    edge = edge_cells(tactical_map)
    assert len(edge) == 2 * 6 + 2 * 3
    assert (2, 2) not in edge and (0, 2) in edge


def test_edge_target_launches_from_itself(tactical_map):
    assert launch_origins(tactical_map, tactical_map.sector("x2y0")) == [(2, 0)]


def test_inner_target_has_every_equally_near_straight_origin(tactical_map):
    assert sorted(launch_origins(tactical_map, tactical_map.sector("x2y2"))) == [
        (0, 2),
        (2, 0),
        (2, 4),
    ]


def test_destroyed_sector_is_a_closer_launch_point(tactical_map):
    destroy(tactical_map, "x2y1")
    assert launch_origins(tactical_map, tactical_map.sector("x2y2")) == [(2, 1)]


def test_distance_to_path(tactical_map):
    path = [(0, 2), (1, 2), (2, 2)]
    assert distance_to_path(tactical_map.sector("x1y0"), path) == 2
    assert distance_to_path(tactical_map.sector("x1y1"), path) == 1


def test_paths_go_from_each_origin_to_the_target(tactical_map):
    target = tactical_map.sector("x2y2")
    assert all(path[-1] == (2, 2) for path in flight_paths(tactical_map, target))


def test_interception_takes_the_safest_equal_path(tactical_map, config):
    target = tactical_map.sector("x2y2")  # through the top it would pass four air defenses
    assert interception.safest_path(tactical_map, config, target) == [(0, 2), (1, 2), (2, 2)]


def test_air_defense_on_the_path_adds_to_the_chance(tactical_map, config):
    target = tactical_map.sector("x3y2")
    ids = {s.id for s in interception.covering(tactical_map, config, target)}
    assert ids == {"x3y1", "x3y0"}  # x3y1 is next to the target, x3y0 only on the path


def test_destroyed_air_defense_clears_the_corridor(tactical_map, config):
    target = tactical_map.sector("x3y2")
    before = interception.chance(tactical_map, config, target, 0)
    destroy(tactical_map, "x3y0")
    assert interception.chance(tactical_map, config, target, 0) < before
