import math
import random

import pytest

from src.core.configs import ConfigLoader
from src.core.input import Action
from src.strike.aim import MIN_ACCURACY, accuracy, aim_bounds, impact_point, place_mark
from src.strike.config import StrikeConfig
from src.strike.map import TacticalMap
from src.strike.regions import Region, area, contains, region_at, regions_for
from tests.strike.test_scene import RUN_RESULT, FixedRng, build, press

SQUARE = Region(polygon=((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)), center=(1.0, 1.0))


@pytest.fixture(scope="module")
def regions():
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    return regions_for(TacticalMap.from_config(config))


def test_contains():
    assert contains(SQUARE.polygon, (1.0, 1.0))
    assert not contains(SQUARE.polygon, (3.0, 1.0))


def test_marks_land_inside_the_region(regions):
    rng = random.Random(4)
    for region in regions.values():
        assert contains(region.polygon, place_mark(region, rng))


def test_mark_falls_back_to_the_center():
    class Outside:
        def uniform(self, low, high):
            return high + 1

    assert place_mark(SQUARE, Outside()) == SQUARE.center


def test_bounds_add_a_margin_and_stay_on_the_map():
    assert aim_bounds(SQUARE, 2.0, cols=6, rows=5) == ((0.0, 2.5), (0.0, 2.5))
    assert aim_bounds(SQUARE, 0.5, cols=6, rows=5) == ((0.0, 2.0), (0.0, 2.0))


def test_impact_point_follows_the_sliders():
    assert impact_point(((1.0, 3.0), (0.0, 4.0)), 0.5, 0.25) == (2.0, 1.0)


def test_accuracy_falls_from_one_to_the_minimum():
    radius = math.sqrt(area(list(SQUARE.polygon)) / math.pi)
    assert accuracy(SQUARE, (1.0, 1.0), (1.0, 1.0)) == 1.0
    halfway = accuracy(SQUARE, (1.0, 1.0), (1.0 + radius / 2, 1.0))
    assert halfway == pytest.approx(1 - (1 - MIN_ACCURACY) / 2)
    assert accuracy(SQUARE, (1.0, 1.0), (9.0, 9.0)) == MIN_ACCURACY


def test_region_at(regions):
    assert region_at(regions, regions["x2y0"].center) == "x2y0"
    assert region_at(regions, (-1.0, -1.0)) is None


def aim_at(scene, manager, point):
    """Stops both sliders exactly over `point`."""
    (x0, x1), (y0, y1) = scene._bounds()
    scene.slider_x.p = (point[0] - x0) / (x1 - x0)
    press(manager, Action.CONFIRM)
    scene.slider_y.p = (point[1] - y0) / (y1 - y0)
    press(manager, Action.CONFIRM)


def test_hitting_the_mark_gives_full_damage():
    manager, scene = build(rng=FixedRng(0.999), run_result=dict(RUN_RESULT, power=100.0))
    press(manager, Action.CONFIRM)
    aim_at(scene, manager, scene.mark)
    snap = scene.snapshot()
    assert snap["aim"]["accuracy"] == pytest.approx(1.0)
    assert snap["report"]["direct_damage"] == pytest.approx(100.0)
    assert snap["report"]["impact_id"] == scene.target_id


def test_missing_the_region_hits_whatever_lies_there():
    manager, scene = build(rng=FixedRng(0.999), run_result=dict(RUN_RESULT, power=100.0))
    press(manager, Action.CONFIRM)  # target x0y0
    neighbour = regions_for(scene.state.tactical_map)["x1y1"].center
    aim_at(scene, manager, neighbour)
    report = scene.snapshot()["report"]
    assert report["target_id"] == "x0y0"
    assert report["impact_id"] == "x1y1"
    assert scene.accuracy < 1.0
