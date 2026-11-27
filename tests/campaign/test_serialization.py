import copy
import json
import random
import re

import pytest

from src.campaign.state import CampaignState, CampaignStateError
from src.core.configs import ConfigLoader
from src.fall.run_result import RunResult
from src.strike.config import StrikeConfig
from src.strike.resolution import resolve_strike


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


def run(power: float) -> RunResult:
    return RunResult(
        tier=2, xp=0.0, stars=3, depth=900.0, power=power, lives_left=1, mode="normal"
    )


@pytest.fixture
def played(config) -> CampaignState:
    state = CampaignState.new(config)
    picker = random.Random(17)
    rng = random.Random(3)
    for _ in range(12):
        state.record_launch()
        target = picker.choice(state.tactical_map.sectors)
        report = resolve_strike(
            state.tactical_map,
            target.id,
            target.id,
            run(picker.choice([200.0, 900.0, 2500.0])),
            config,
            rng,
        )
        state.update_destruction(report.destruction_after)
        state.apply_milestones(config.milestones)
        state.record_strike(900.0, 3)
    return state


@pytest.fixture
def payload(played) -> dict:
    return played.to_dict()


def test_fresh_state_round_trips(config):
    state = CampaignState.new(config)
    assert CampaignState.from_dict(state.to_dict()) == state


def test_played_state_has_progress(played):
    assert played.destruction > 0.0
    assert any(sector.destroyed for sector in played.tactical_map.sectors)


def test_round_trip_after_seeded_strikes(played):
    assert CampaignState.from_dict(played.to_dict()) == played


def test_round_trip_through_json(played):
    restored = CampaignState.from_dict(json.loads(json.dumps(played.to_dict())))
    assert restored == played
    assert restored.to_dict() == played.to_dict()


def test_restored_state_is_independent_and_keeps_map_shape(played):
    restored = CampaignState.from_dict(played.to_dict())
    assert (restored.tactical_map.cols, restored.tactical_map.rows) == (
        played.tactical_map.cols,
        played.tactical_map.rows,
    )
    restored.tactical_map.sectors[0].hp = -5.0
    assert restored != played
    assert restored.tactical_map.at(1, 1) is restored.tactical_map.sector("x1y1")


def test_equality_compares_every_serialized_field(played):
    other = CampaignState.from_dict(played.to_dict())
    assert other == played
    other.stats.attempts += 1
    assert other != played
    other = CampaignState.from_dict(played.to_dict())
    other.mod_unlocked = not other.mod_unlocked
    assert other != played
    other = CampaignState.from_dict(played.to_dict())
    other.destruction = 0.0
    assert other != played
    assert played != object()


def test_from_dict_does_not_mutate_input(payload):
    before = copy.deepcopy(payload)
    CampaignState.from_dict(payload)
    assert payload == before


def test_complete_state_round_trips(config):
    state = CampaignState.new(config)
    for sector in state.tactical_map.sectors:
        sector.hp, sector.destroyed = 0.0, True
    state.update_destruction(100.0)
    restored = CampaignState.from_dict(state.to_dict())
    assert restored == state
    assert restored.complete is True


def raises_naming(payload: dict, key: str) -> None:
    with pytest.raises(CampaignStateError) as caught:
        CampaignState.from_dict(payload)
    assert re.search(rf"(^|[.\s]){re.escape(key)}(?=[:,])", str(caught.value))


@pytest.mark.parametrize(
    "key",
    [
        "destruction",
        "sectors",
        "tier_max",
        "max_lives",
        "mod_unlocked",
        "stats",
        "milestones_reached",
    ],
)
def test_missing_top_level_key(payload, key):
    del payload[key]
    raises_naming(payload, key)


@pytest.mark.parametrize("key", ["id", "type", "hp", "max_hp", "destroyed", "x", "y"])
def test_missing_sector_key(payload, key):
    del payload["sectors"][3][key]
    raises_naming(payload, key)


@pytest.mark.parametrize("key", ["attempts", "strikes", "max_depth", "total_stars"])
def test_missing_stat_key(payload, key):
    del payload["stats"][key]
    raises_naming(payload, key)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("destruction", "10"),
        ("destruction", True),
        ("destruction", None),
        ("sectors", {}),
        ("sectors", "x"),
        ("tier_max", "2"),
        ("tier_max", 2.5),
        ("tier_max", True),
        ("max_lives", None),
        ("mod_unlocked", 0),
        ("mod_unlocked", "false"),
        ("stats", []),
    ],
)
def test_wrong_top_level_type(payload, key, value):
    payload[key] = value
    raises_naming(payload, key)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("id", 5),
        ("type", None),
        ("hp", "10"),
        ("hp", True),
        ("max_hp", "10"),
        ("destroyed", 0),
        ("destroyed", "no"),
        ("x", 1.5),
        ("y", "0"),
        ("x", True),
    ],
)
def test_wrong_sector_type(payload, key, value):
    payload["sectors"][2][key] = value
    raises_naming(payload, key)


def test_sector_entry_not_an_object(payload):
    payload["sectors"][0] = "x0y0"
    with pytest.raises(CampaignStateError):
        CampaignState.from_dict(payload)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("attempts", "1"),
        ("strikes", 1.5),
        ("max_depth", "9"),
        ("max_depth", None),
        ("total_stars", True),
    ],
)
def test_wrong_stat_type(payload, key, value):
    payload["stats"][key] = value
    raises_naming(payload, key)


def test_payload_not_an_object():
    for data in (None, [], "state", 5):
        with pytest.raises(CampaignStateError):
            CampaignState.from_dict(data)


@pytest.mark.parametrize("value", [120, 100.5, -1, -0.001, float("nan")])
def test_destruction_out_of_range(payload, value):
    payload["destruction"] = value
    raises_naming(payload, "destruction")


@pytest.mark.parametrize("value", [0, 100, 100.0, 42.5])
def test_destruction_bounds_accepted(payload, value):
    payload["destruction"] = value
    payload["milestones_reached"] = []  # only the destruction bounds are under test
    assert CampaignState.from_dict(payload).destruction == value


def test_hp_above_max_hp(payload):
    sector = payload["sectors"][4]
    sector["hp"] = sector["max_hp"] + 1
    sector["destroyed"] = False
    raises_naming(payload, "hp")


def test_hp_negative(payload):
    sector = payload["sectors"][4]
    sector["hp"] = -1
    sector["destroyed"] = True
    raises_naming(payload, "hp")


def test_destroyed_with_positive_hp(payload):
    sector = next(s for s in payload["sectors"] if s["hp"] > 0)
    sector["destroyed"] = True
    raises_naming(payload, "destroyed")


def test_not_destroyed_with_zero_hp(payload):
    sector = payload["sectors"][0]
    sector["hp"] = 0
    sector["destroyed"] = False
    raises_naming(payload, "destroyed")


def test_duplicate_ids(payload):
    payload["sectors"][5]["id"] = payload["sectors"][4]["id"]
    raises_naming(payload, "id")


def test_duplicate_positions(payload):
    payload["sectors"][5]["x"] = payload["sectors"][4]["x"]
    payload["sectors"][5]["y"] = payload["sectors"][4]["y"]
    raises_naming(payload, "x")
    raises_naming(payload, "y")


def test_negative_sector_position(payload):
    payload["sectors"][0]["x"] = -1
    raises_naming(payload, "x")


def test_sparse_or_unordered_sectors(payload):
    del payload["sectors"][7]
    with pytest.raises(CampaignStateError) as caught:
        CampaignState.from_dict(payload)
    assert "sectors" in str(caught.value)


def test_empty_sectors(payload):
    payload["sectors"] = []
    raises_naming(payload, "sectors")


@pytest.mark.parametrize("key", ["attempts", "strikes", "max_depth", "total_stars"])
def test_negative_stat(payload, key):
    payload["stats"][key] = -1
    raises_naming(payload, key)


def test_only_domain_error_is_raised(payload):
    mutations = [
        lambda d: d.update(destruction=None),
        lambda d: d["sectors"].append(None),
        lambda d: d["sectors"][0].update(hp=float("nan")),
        lambda d: d["stats"].update(max_depth=-0.5),
        lambda d: d.update(stats=None),
    ]
    for mutate in mutations:
        broken = copy.deepcopy(payload)
        mutate(broken)
        with pytest.raises(CampaignStateError):
            CampaignState.from_dict(broken)


def test_error_is_value_error():
    assert issubclass(CampaignStateError, ValueError)


def raises_naming_with_config(payload: dict, key: str, config: StrikeConfig) -> None:
    with pytest.raises(CampaignStateError) as caught:
        CampaignState.from_dict(payload, config)
    assert re.search(rf"(^|[.\s]){re.escape(key)}(?=[:,])", str(caught.value))


def test_max_lives_below_one(payload):
    payload["max_lives"] = 0
    raises_naming(payload, "max_lives")


def test_tier_max_negative(payload):
    payload["tier_max"] = -1
    raises_naming(payload, "tier_max")


def test_unknown_sector_type_with_config(payload, config):
    payload["sectors"][6]["type"] = "no_such_type"
    raises_naming_with_config(payload, "sectors[6].type", config)


def test_destruction_too_high_for_fresh_state(config):
    data = CampaignState.new(config).to_dict()
    data["destruction"] = 99
    raises_naming_with_config(data, "destruction", config)


def test_destruction_zero_with_destroyed_sector(config):
    data = CampaignState.new(config).to_dict()
    data["sectors"][0]["hp"] = 0
    data["sectors"][0]["destroyed"] = True
    data["destruction"] = 0
    raises_naming_with_config(data, "destruction", config)


def test_played_state_round_trips_with_config(played, config):
    assert CampaignState.from_dict(played.to_dict(), config) == played
