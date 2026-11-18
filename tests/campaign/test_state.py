import json

import pytest

from src.campaign.state import CampaignState
from src.core.configs import ConfigLoader
from src.strike.config import StrikeConfig
from src.strike.map import destruction_percent


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


@pytest.fixture
def state(config) -> CampaignState:
    return CampaignState.new(config)


def test_new_campaign_to_dict_shape(state):
    data = state.to_dict()
    assert set(data) == {
        "destruction",
        "sectors",
        "tier_max",
        "max_lives",
        "mod_unlocked",
        "stats",
        "milestones_reached",
        "mode",
        "journal_seen",
        "craters",
    }
    assert len(data["sectors"]) == 30
    for sector in data["sectors"]:
        assert set(sector) == {"id", "type", "hp", "max_hp", "destroyed", "x", "y"}
        assert sector["destroyed"] is False
        assert sector["hp"] == sector["max_hp"]
    assert data["destruction"] == 0
    assert (data["tier_max"], data["max_lives"], data["mod_unlocked"]) == (2, 3, False)
    assert data["stats"] == {"attempts": 0, "strikes": 0, "max_depth": 0, "total_stars": 0}
    assert set(data["stats"]) == {"attempts", "strikes", "max_depth", "total_stars"}


def test_to_dict_has_no_derived_values(state):
    data = state.to_dict()
    for key in ("complete", "labels", "grid", "captions"):
        assert key not in data
    json.dumps(data)


def test_to_dict_follows_live_sector_state(state):
    sector = state.tactical_map.sector("x5y0")
    sector.hp = 0
    sector.destroyed = True
    listed = {item["id"]: item for item in state.to_dict()["sectors"]}["x5y0"]
    assert (listed["hp"], listed["destroyed"]) == (0, True)


def test_campaign_parameters_come_from_config(config):
    custom = StrikeConfig.from_dict(
        {
            **_raw(),
            "campaign": {"tier_max": 4, "max_lives": 5, "mod_unlocked": True},
        }
    )
    data = CampaignState.new(custom).to_dict()
    assert (data["tier_max"], data["max_lives"], data["mod_unlocked"]) == (4, 5, True)


def _raw() -> dict:
    return ConfigLoader().load("sectors.json")


def test_destruction_zero_when_fresh(state, config):
    assert state.destruction == 0
    assert destruction_percent(state.tactical_map) == 0


def test_one_fuel_depot_destroyed_in_shipped_config(state, config):
    depot = state.tactical_map.sector("x5y0")
    depot.hp, depot.destroyed = 0.0, True
    total = sum(s.max_hp for s in state.tactical_map.sectors)
    assert destruction_percent(state.tactical_map) == pytest.approx(100 * depot.max_hp / total)


def test_partial_damage_counts_towards_destruction(state):
    bunker = state.tactical_map.sector("x0y0")
    bunker.hp = bunker.max_hp / 2
    total = sum(s.max_hp for s in state.tactical_map.sectors)
    assert destruction_percent(state.tactical_map) == pytest.approx(50 * bunker.max_hp / total)


def test_all_but_one_destroyed_is_below_100(state, config):
    for sector in state.tactical_map.sectors[1:]:
        sector.destroyed = True
    assert destruction_percent(state.tactical_map) < 100
    assert state.complete is False


def test_all_destroyed_is_exactly_100_and_complete(state, config):
    for sector in state.tactical_map.sectors:
        sector.destroyed = True
    assert destruction_percent(state.tactical_map) == 100.0
    assert state.complete is True


def test_destruction_percent_is_below_100_for_tiny_remainder(config):
    raw = _raw()
    raw["types"] = {
        **raw["types"],
        "bunker": {**raw["types"]["bunker"], "weight": 1e18},
        "air_defense": {**raw["types"]["air_defense"], "weight": 1e-9},
    }
    custom = StrikeConfig.from_dict(raw)
    state = CampaignState.new(custom)
    for sector in state.tactical_map.sectors:
        sector.destroyed = sector.type != "air_defense"
    assert destruction_percent(state.tactical_map) < 100.0


def test_update_destruction_never_lowers(state):
    state.update_destruction(40.0)
    state.update_destruction(10.0)
    assert state.destruction == 40.0
    state.update_destruction(55.5)
    assert state.destruction == 55.5


def test_update_destruction_clamps_to_range(state):
    state.update_destruction(-5.0)
    assert state.destruction == 0.0
    state.update_destruction(250.0)
    assert state.destruction == 100.0


def test_record_launch_counts_attempts(state):
    state.record_launch()
    state.record_launch()
    assert state.stats.attempts == 2
    assert state.stats.strikes == 0


def test_record_strike_updates_stats(state):
    state.record_strike(depth=1200.5, stars=3)
    assert (state.stats.strikes, state.stats.max_depth, state.stats.total_stars) == (1, 1200.5, 3)
    state.record_strike(depth=800.0, stars=2)
    assert (state.stats.strikes, state.stats.max_depth, state.stats.total_stars) == (2, 1200.5, 5)
    state.record_strike(depth=3000.0, stars=0)
    assert (state.stats.strikes, state.stats.max_depth, state.stats.total_stars) == (3, 3000.0, 5)
    assert state.stats.attempts == 0
