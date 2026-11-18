from collections import Counter

import pytest
from fastapi.testclient import TestClient

from src.core.configs import ConfigLoader
from src.main import app
from src.strike.config import StrikeConfig
from src.strike.map import TacticalMap
from src.strike.regions import area, build_regions, centroid, clip, target_areas


@pytest.fixture(scope="module")
def tactical_map() -> TacticalMap:
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    return TacticalMap.from_config(config)


@pytest.fixture(scope="module")
def regions(tactical_map):
    return build_regions(tactical_map)


def test_clip_keeps_one_side_of_a_line():
    square = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
    assert sorted(clip(square, 1.0, 0.0, 1.0)) == [(0.0, 0.0), (0.0, 2.0), (1.0, 0.0), (1.0, 2.0)]
    assert clip(square, 1.0, 0.0, -1.0) == []


def test_area_and_centroid_of_a_square():
    square = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
    assert area(square) == 4.0
    assert centroid(square) == (1.0, 1.0)


def test_every_sector_has_a_region(tactical_map, regions):
    assert set(regions) == {s.id for s in tactical_map.sectors}
    assert all(len(region.polygon) >= 3 for region in regions.values())


def test_regions_tile_the_whole_map(tactical_map, regions):
    total = sum(area(list(region.polygon)) for region in regions.values())
    assert total == pytest.approx(tactical_map.cols * tactical_map.rows, rel=1e-3)


def test_region_area_follows_hp(tactical_map, regions):
    targets = target_areas(tactical_map)
    for sector_id, region in regions.items():
        assert area(list(region.polygon)) == pytest.approx(targets[sector_id], rel=0.15)
    command = area(list(regions["x2y0"].polygon))
    depot = area(list(regions["x4y0"].polygon))
    assert command > 2.5 * depot


def test_centers_lie_inside_the_map(tactical_map, regions):
    for region in regions.values():
        x, y = region.center
        assert 0 < x < tactical_map.cols and 0 < y < tactical_map.rows


def test_inner_borders_are_jagged_and_shared(regions):
    counts = Counter(point for region in regions.values() for point in region.polygon)
    jag_points = [point for point, count in counts.items() if count == 2]
    assert len(jag_points) > 100  # shared border points appear in both neighbouring regions


def test_regions_are_deterministic(tactical_map, regions):
    assert build_regions(tactical_map) == regions
    assert build_regions(tactical_map, seed=8) != regions


def test_regions_endpoint():
    payload = TestClient(app).get("/api/regions").json()
    assert (payload["cols"], payload["rows"]) == (6, 5)
    assert len(payload["regions"]) == 30
    assert set(payload["regions"]["x2y0"]) == {"polygon", "center"}
