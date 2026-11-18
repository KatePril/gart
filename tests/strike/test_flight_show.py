import pytest

from src.campaign.state import CampaignState, CampaignStateError
from src.core.configs import ConfigLoader
from src.core.input import Action
from src.strike.aim import CRATER_MAX, CRATER_MIN, crater_radius
from src.strike.config import StrikeConfig
from src.strike.flight import OUTSIDE, edge_point
from src.strike.map import TacticalMap
from tests.strike.test_scene import FixedRng, build, finish_strike, press


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


@pytest.mark.parametrize(
    ("cell", "point"),
    [
        ((2, 0), (2.5, -OUTSIDE)),
        ((3, 4), (3.5, 5 + OUTSIDE)),
        ((0, 2), (-OUTSIDE, 2.5)),
        ((5, 2), (6 + OUTSIDE, 2.5)),
    ],
)
def test_edge_point_lies_beyond_the_nearest_edge(config, cell, point):
    assert edge_point(TacticalMap.from_config(config), cell) == point


def test_crater_radius_grows_with_damage_and_is_capped():
    assert crater_radius(0) == CRATER_MIN
    assert crater_radius(600) > crater_radius(100)
    assert crater_radius(1e9) == CRATER_MAX


def test_report_carries_the_flight_replay():
    manager, scene = build(rng=FixedRng(0.999))
    report = finish_strike(manager, scene, steps=2)
    flight = report["flight"]
    assert flight["impact"] == pytest.approx(list(scene.impact))
    assert flight["origin"][1] < 0  # the target sits on the top edge: the strike comes from above
    assert flight["intercepted"] is False
    assert set(flight["shooters"]) <= {s.id for s in scene.state.tactical_map.sectors}
    assert all(not s["destroyed"] for s in flight["sectors_before"])


def test_strike_from_a_captured_sector_starts_at_its_center():
    manager, scene = build(destroyed=["x2y1"], rng=FixedRng(0.999))
    scene.select("x2y2")
    press(manager, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    origin = scene.snapshot()["report"]["flight"]["origin"]
    center = scene._region("x2y1").center
    assert origin == pytest.approx(list(center))


def test_hit_leaves_a_crater_and_interception_does_not():
    manager, scene = build(rng=FixedRng(0.999))
    finish_strike(manager, scene, steps=2)
    assert len(scene.state.craters) == 1
    manager, scene = build(rng=FixedRng(0.0))
    finish_strike(manager, scene, steps=2)
    assert scene.state.craters == []


def test_craters_are_saved_and_capped(config):
    state = CampaignState.new(config)
    for i in range(100):
        state.add_crater(i * 0.01, 1.0, 0.2)
    assert len(state.craters) == 80 and state.craters[0]["x"] == pytest.approx(0.2)
    restored = CampaignState.from_dict(state.to_dict(), config)
    assert restored.craters == state.craters


def test_old_saves_have_no_craters(config):
    data = CampaignState.new(config).to_dict()
    del data["craters"]
    assert CampaignState.from_dict(data, config).craters == []


@pytest.mark.parametrize("craters", ["x", [{"x": 1, "y": 1}], [{"x": 1, "y": 1, "r": -1}]])
def test_invalid_craters(config, craters):
    data = CampaignState.new(config).to_dict()
    data["craters"] = craters
    with pytest.raises(CampaignStateError):
        CampaignState.from_dict(data, config)
