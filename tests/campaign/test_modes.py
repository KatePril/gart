import copy

import pytest

from src.campaign.state import CampaignState, CampaignStateError
from src.core.configs import ConfigError, ConfigLoader
from src.core.input import Action
from src.strike.config import DEFAULT_MODE, ModeConfig, StrikeConfig
from tests.campaign.test_hub import build, press


@pytest.fixture(scope="module")
def raw() -> dict:
    return ConfigLoader().load("sectors.json")


@pytest.fixture(scope="module")
def config(raw) -> StrikeConfig:
    return StrikeConfig.from_dict(raw)


@pytest.fixture
def state(config) -> CampaignState:
    return CampaignState.new(config)


def test_shipped_modes(config):
    assert config.modes == {
        "normal": ModeConfig(label_key="modes.normal", xp_multiplier=1.0),
        "hardcore": ModeConfig(label_key="modes.hardcore", xp_multiplier=1.5, fixed_lives=1),
    }


def test_modes_default_to_normal_only(raw):
    data = copy.deepcopy(raw)
    del data["modes"]
    assert list(StrikeConfig.from_dict(data).modes) == [DEFAULT_MODE]


@pytest.mark.parametrize(
    "modes",
    [
        [],
        {"hardcore": {"label": "H", "xp_multiplier": 1.5}},
        {"normal": "x"},
        {"normal": {"xp_multiplier": 1.0}},
        {"normal": {"label": 5, "xp_multiplier": 1.0}},
        {"normal": {"label": "N", "xp_multiplier": 0}},
        {"normal": {"label": "N", "xp_multiplier": 1.0, "fixed_lives": 0}},
        {"normal": {"label": "N", "xp_multiplier": 1.0, "fixed_lives": 1.5}},
    ],
)
def test_invalid_modes(raw, modes):
    data = copy.deepcopy(raw)
    data["modes"] = modes
    with pytest.raises(ConfigError) as error:
        StrikeConfig.from_dict(data)
    assert "modes" in str(error.value)


def test_new_campaign_is_normal(state, config):
    assert state.mode == "normal"
    assert state.fall_params(config) == {
        "tier_max": 2,
        "max_lives": 3,
        "mod_unlocked": False,
        "xp_multiplier": 1.0,
        "mode": "normal",
    }


def test_hardcore_has_one_life_even_after_life_milestones(state, config):
    state.mode = "hardcore"
    state.max_lives = 4
    params = state.fall_params(config)
    assert (params["max_lives"], params["xp_multiplier"], params["mode"]) == (1, 1.5, "hardcore")


def test_next_mode_cycles_in_config_order(state, config):
    state.next_mode(config)
    assert state.mode == "hardcore"
    state.next_mode(config)
    assert state.mode == "normal"


def test_next_mode_recovers_from_unknown_mode(state, config):
    state.mode = "gone"
    state.next_mode(config)
    assert state.mode == "normal"


def test_mode_round_trips(state, config):
    state.mode = "hardcore"
    assert CampaignState.from_dict(state.to_dict(), config).mode == "hardcore"


def test_save_without_mode_loads_as_normal(state, config):
    data = state.to_dict()
    del data["mode"]
    assert CampaignState.from_dict(data, config).mode == "normal"


@pytest.mark.parametrize("mode", [5, None, "unknown"])
def test_invalid_saved_mode(state, config, mode):
    data = state.to_dict()
    data["mode"] = mode
    with pytest.raises(CampaignStateError) as error:
        CampaignState.from_dict(data, config)
    assert "mode" in str(error.value)


def test_hub_launches_fall_with_mode_params(config):
    state = CampaignState.new(config)
    state.mode = "hardcore"
    manager, _ = build(state=state)
    assert manager.snapshot()["mode_label"] == "Хардкор"
    assert manager.snapshot()["lives"] == 1
    press(manager, Action.CONFIRM)
    fall = manager.current
    assert (fall.max_lives, fall.xp_multiplier, fall.mode) == (1, 1.5, "hardcore")
    assert fall.build_result().mode == "hardcore"
