import copy

import pytest

from src.core.configs import ConfigLoader
from src.strike import interception
from src.strike.config import StrikeConfig
from src.strike.map import TacticalMap

INTERCEPTION = {
    "base_chance": 0.1,
    "coverage_per_air_defense": 0.2,
    "coverage_radius": 1,
    "tier_reduction": 0.05,
    "min_chance": 0.0,
    "max_chance": 0.9,
    "power_radius": 1,
    "unpowered_factor": 0.5,
}


def type_block(trait, bonus=0.0):
    return {
        "label": "T",
        "hp": 100,
        "weight": 1,
        "armor": 0.0,
        "interception_bonus": bonus,
        "trait": trait,
    }


def build(layout, names=None, **overrides):
    names = names or {}
    air = names.get("air", "air_defense")
    gen = names.get("gen", "generator")
    data = {
        "campaign": {"tier_max": 2, "max_lives": 3, "mod_unlocked": False},
        "grid": {"cols": len(layout), "rows": 1},
        "damage": {"damage_per_power": 1.0, "splash_ratio": 0.5},
        "interception": {**INTERCEPTION, **overrides},
        "aiming": {"window_cells": 2.0, "sweep_time": 1.0},
        "types": {
            air: type_block("air_cover"),
            gen: type_block("power_supply"),
            "bunker": type_block("none"),
            "command_center": type_block("command", 0.1),
        },
        "layout": [layout],
    }
    config = StrikeConfig.from_dict(copy.deepcopy(data))
    return TacticalMap.from_config(config), config


LAYOUT = ["command_center", "bunker", "air_defense", "generator", "bunker"]


def raw(tactical_map, config, sector_id, tier=0):
    return interception.raw_chance(tactical_map, config, tactical_map.sector(sector_id), tier)


def chance(tactical_map, config, sector_id, tier=0):
    return interception.chance(tactical_map, config, tactical_map.sector(sector_id), tier)


class StubRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


@pytest.fixture(scope="module")
def shipped():
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    return TacticalMap.from_config(config), config


def test_shipped_command_center_values_at_tier_zero(shipped):
    tactical_map, config = shipped
    command = next(s for s in tactical_map.sectors if s.type == "command_center")
    assert interception.raw_chance(tactical_map, config, command, 0) == pytest.approx(0.75)
    assert interception.chance(tactical_map, config, command, 0) == pytest.approx(0.75)


@pytest.mark.parametrize("tier", range(5))
def test_shipped_command_center_is_densest_defense(shipped, tier):
    tactical_map, config = shipped
    command = next(s for s in tactical_map.sectors if s.type == "command_center")
    command_raw = interception.raw_chance(tactical_map, config, command, tier)
    for sector in tactical_map.sectors:
        if sector is not command:
            assert command_raw > interception.raw_chance(tactical_map, config, sector, tier)


def test_raw_adds_base_bonus_and_coverage():
    tactical_map, config = build(LAYOUT)
    assert raw(tactical_map, config, "x0y0") == pytest.approx(0.1 + 0.1)
    assert raw(tactical_map, config, "x1y0") == pytest.approx(0.1 + 0.2)
    assert raw(tactical_map, config, "x4y0") == pytest.approx(0.1)


def test_coverage_includes_own_cell_of_air_defense():
    tactical_map, config = build(LAYOUT)
    air = tactical_map.sector("x2y0")
    assert interception.coverage(tactical_map, config, air) == pytest.approx(0.2)


def test_coverage_radius_is_chebyshev_bound():
    tactical_map, config = build(LAYOUT)
    assert interception.coverage(tactical_map, config, tactical_map.sector("x4y0")) == 0.0
    assert interception.coverage(tactical_map, config, tactical_map.sector("x3y0")) > 0.0


def test_lower_clamp_gives_zero_chance():
    tactical_map, config = build(LAYOUT)
    assert raw(tactical_map, config, "x4y0", tier=4) < 0.0
    assert chance(tactical_map, config, "x4y0", tier=4) == 0.0


def test_upper_clamp_gives_max_chance():
    tactical_map, config = build(LAYOUT, max_chance=0.25)
    assert raw(tactical_map, config, "x1y0") > 0.25
    assert chance(tactical_map, config, "x1y0") == 0.25


def test_chance_inside_bounds_is_raw():
    tactical_map, config = build(LAYOUT)
    assert chance(tactical_map, config, "x1y0") == pytest.approx(raw(tactical_map, config, "x1y0"))


def test_destroyed_air_defense_lowers_raw_by_its_contribution():
    tactical_map, config = build(LAYOUT)
    before = raw(tactical_map, config, "x1y0")
    tactical_map.sector("x2y0").destroyed = True
    after = raw(tactical_map, config, "x1y0")
    assert before - after == pytest.approx(0.2 * 1.0)


def test_unpowered_air_defense_contributes_reduced_coverage():
    tactical_map, config = build(LAYOUT)
    air = tactical_map.sector("x2y0")
    assert interception.power_factor(tactical_map, config, air) == 1.0
    before = raw(tactical_map, config, "x1y0")
    tactical_map.sector("x3y0").destroyed = True
    assert interception.power_factor(tactical_map, config, air) == 0.5
    assert before - raw(tactical_map, config, "x1y0") == pytest.approx(0.2 * 0.5)


def test_second_generator_in_range_keeps_full_contribution():
    layout = ["command_center", "bunker", "air_defense", "generator", "generator"]
    tactical_map, config = build(layout, power_radius=2)
    air = tactical_map.sector("x2y0")
    before = raw(tactical_map, config, "x1y0")
    tactical_map.sector("x3y0").destroyed = True
    assert interception.power_factor(tactical_map, config, air) == 1.0
    assert raw(tactical_map, config, "x1y0") == pytest.approx(before)
    tactical_map.sector("x4y0").destroyed = True
    assert interception.power_factor(tactical_map, config, air) == 0.5


def test_generator_out_of_range_does_not_power():
    layout = ["command_center", "bunker", "air_defense", "generator", "generator"]
    tactical_map, config = build(layout, power_radius=1)
    tactical_map.sector("x3y0").destroyed = True
    air = tactical_map.sector("x2y0")
    assert interception.power_factor(tactical_map, config, air) == 0.5


def test_destroyed_command_center_removes_coverage_everywhere():
    tactical_map, config = build(LAYOUT)
    assert interception.coverage(tactical_map, config, tactical_map.sector("x1y0")) > 0.0
    tactical_map.sector("x0y0").destroyed = True
    assert tactical_map.sector("x2y0").destroyed is False
    for sector in tactical_map.sectors:
        assert interception.coverage(tactical_map, config, sector) == 0.0
    assert raw(tactical_map, config, "x1y0") == pytest.approx(0.1)


def test_raw_falls_by_tier_reduction_per_tier():
    tactical_map, config = build(LAYOUT)
    for tier in range(4):
        step = raw(tactical_map, config, "x1y0", tier) - raw(tactical_map, config, "x1y0", tier + 1)
        assert step == pytest.approx(0.05)


def test_roles_are_found_by_trait_not_by_type_name():
    layout = ["command_center", "bunker", "sam_site", "diesel", "bunker"]
    tactical_map, config = build(layout, names={"air": "sam_site", "gen": "diesel"})
    assert raw(tactical_map, config, "x1y0") == pytest.approx(0.1 + 0.2)
    tactical_map.sector("x3y0").destroyed = True
    assert raw(tactical_map, config, "x1y0") == pytest.approx(0.1 + 0.1)


def test_roll_is_intercepted_only_below_chance():
    assert interception.roll(StubRng(0.29), 0.3) is True
    assert interception.roll(StubRng(0.31), 0.3) is False


def test_roll_equal_to_chance_is_not_intercepted():
    assert interception.roll(StubRng(0.3), 0.3) is False


def test_roll_with_zero_chance_never_intercepts():
    assert interception.roll(StubRng(0.0), 0.0) is False
    assert interception.roll(StubRng(0.5), 0.0) is False
