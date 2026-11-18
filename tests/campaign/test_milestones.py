import copy

import pytest

from src.campaign.state import CampaignState, CampaignStateError
from src.core.configs import ConfigError, ConfigLoader
from src.core.input import Action
from src.strike.config import MilestoneConfig, StrikeConfig
from src.strike.map import destruction_percent
from tests.strike.test_scene import RUN_RESULT, build, press


@pytest.fixture(scope="module")
def raw() -> dict:
    return ConfigLoader().load("sectors.json")


@pytest.fixture(scope="module")
def config(raw) -> StrikeConfig:
    return StrikeConfig.from_dict(raw)


@pytest.fixture
def state(config) -> CampaignState:
    return CampaignState.new(config)


def destroy_until(state: CampaignState, config: StrikeConfig, percent: float) -> None:
    """Destroys sectors in map order until the destruction reaches `percent`."""
    for sector in state.tactical_map.sectors:
        if destruction_percent(state.tactical_map, config.types) >= percent:
            break
        sector.hp, sector.destroyed = 0.0, True
    state.update_destruction(destruction_percent(state.tactical_map, config.types))


def test_shipped_milestones(config):
    assert config.milestones == (
        MilestoneConfig(at=25, tier_max=1),
        MilestoneConfig(at=50, tier_max=1, max_lives=1),
        MilestoneConfig(at=75, unlock_mod=True),
        MilestoneConfig(at=100),
    )


def test_milestones_are_optional(raw):
    data = copy.deepcopy(raw)
    del data["milestones"]
    assert StrikeConfig.from_dict(data).milestones == ()


@pytest.mark.parametrize(
    "milestones",
    [
        {"at": 25},
        [5],
        [{}],
        [{"at": "25"}],
        [{"at": 0}],
        [{"at": 101}],
        [{"at": 50}, {"at": 25}],
        [{"at": 25}, {"at": 25}],
        [{"at": 25, "tier_max": -1}],
        [{"at": 25, "tier_max": 1.5}],
        [{"at": 25, "max_lives": True}],
        [{"at": 25, "unlock_mod": 1}],
    ],
)
def test_invalid_milestones(raw, milestones):
    data = copy.deepcopy(raw)
    data["milestones"] = milestones
    with pytest.raises(ConfigError) as error:
        StrikeConfig.from_dict(data)
    assert "sectors.json" in str(error.value) and "milestones" in str(error.value)


def test_nothing_granted_before_the_first_milestone(state, config):
    destroy_until(state, config, 10)
    assert state.apply_milestones(config.milestones) == []
    assert (state.tier_max, state.max_lives, state.mod_unlocked) == (2, 3, False)
    assert state.milestones_reached == []


def test_first_milestone_raises_tier_max_once(state, config):
    destroy_until(state, config, 25)
    assert [m.at for m in state.apply_milestones(config.milestones)] == [25]
    assert state.apply_milestones(config.milestones) == []
    assert (state.tier_max, state.max_lives, state.mod_unlocked) == (3, 3, False)
    assert state.milestones_reached == [25]


def test_big_jump_grants_every_passed_milestone(state, config):
    destroy_until(state, config, 80)
    assert [m.at for m in state.apply_milestones(config.milestones)] == [25, 50, 75]
    assert (state.tier_max, state.max_lives, state.mod_unlocked) == (4, 4, True)


def test_milestones_accumulate_over_strikes(state, config):
    for percent in (30, 55, 76):
        destroy_until(state, config, percent)
        state.apply_milestones(config.milestones)
    assert state.milestones_reached == [25, 50, 75]
    assert (state.tier_max, state.max_lives, state.mod_unlocked) == (4, 4, True)


def test_full_destruction_reaches_the_last_milestone(state, config):
    destroy_until(state, config, 100)
    assert state.complete
    assert [m.at for m in state.apply_milestones(config.milestones)] == [25, 50, 75, 100]


def test_milestones_round_trip(state, config):
    destroy_until(state, config, 55)
    state.apply_milestones(config.milestones)
    restored = CampaignState.from_dict(state.to_dict(), config)
    assert restored == state
    assert restored.milestones_reached == [25, 50]
    assert restored.apply_milestones(config.milestones) == []


@pytest.mark.parametrize(
    ("reached", "message"),
    [
        (["25"], "expected a number"),
        ([True], "expected a number"),
        ([50, 25], "strictly increasing"),
        ([25, 25], "strictly increasing"),
        ([25, 50, 75], "must not exceed destruction"),
        ([], "inconsistent with destruction"),
        ([50], "inconsistent with destruction"),
    ],
)
def test_invalid_milestones_reached(state, config, reached, message):
    destroy_until(state, config, 55)
    state.apply_milestones(config.milestones)
    payload = state.to_dict()
    payload["milestones_reached"] = reached
    with pytest.raises(CampaignStateError) as error:
        CampaignState.from_dict(payload, config)
    assert "milestones_reached" in str(error.value) and message in str(error.value)


def strike_once(state):
    manager, scene = build(state=state, run_result=dict(RUN_RESULT))
    for _ in range(3):  # select target, stop x slider, stop y slider
        press(manager, Action.CONFIRM)
    assert scene.phase.value == "report"
    return scene


def test_strike_grants_milestones_and_reports_them(config):
    state = CampaignState.new(config)
    destroy_until(state, config, 25)
    scene = strike_once(state)
    snap = scene.snapshot()
    assert snap["milestones"][0] == {"at": 25, "tier_max": 1, "max_lives": 0, "unlock_mod": False}
    assert snap["campaign"]["milestones_reached"][0] == 25
    assert state.tier_max >= 3


def test_strike_without_new_milestone_reports_none(config):
    scene = strike_once(CampaignState.new(config))
    assert scene.snapshot()["milestones"] == []
