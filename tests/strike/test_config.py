import copy
from collections import Counter

import pytest

from src.core.configs import ConfigError, ConfigLoader
from src.strike.config import StrikeConfig, Trait
from src.strike.map import TacticalMap


def small_data() -> dict:
    return {
        "campaign": {"tier_max": 2, "max_lives": 3, "mod_unlocked": False},
        "grid": {"cols": 2, "rows": 2},
        "damage": {"damage_per_power": 1.0, "splash_ratio": 0.5},
        "interception": {
            "base_chance": 0.1,
            "coverage_per_air_defense": 0.2,
            "coverage_radius": 1,
            "tier_reduction": 0.1,
            "min_chance": 0.0,
            "max_chance": 0.5,
            "power_radius": 1,
            "unpowered_factor": 0.5,
        },
        "aiming": {"window_cells": 1.0, "sweep_time": 2.0},
        "types": {
            "command_center": {
                "label": "c", "hp": 10, "weight": 5, "armor": 0.0,
                "interception_bonus": 0.0, "trait": "command",
            },
            "bunker": {
                "label": "b", "hp": 20, "weight": 2, "armor": 0.5,
                "interception_bonus": 0.0, "trait": "none",
            },
            "fuel_depot": {
                "label": "f", "hp": 5, "weight": 1, "armor": 0.0,
                "interception_bonus": 0.0, "trait": "explosion", "explosion_damage": 7,
            },
        },
        "layout": [["command_center", "bunker"], ["bunker", "fuel_depot"]],
    }


def mutated(path: list, value) -> dict:
    data = copy.deepcopy(small_data())
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return data


def removed(path: list) -> dict:
    data = copy.deepcopy(small_data())
    target = data
    for key in path[:-1]:
        target = target[key]
    del target[path[-1]]
    return data


def test_small_data_parses():
    config = StrikeConfig.from_dict(small_data())
    assert config.types["fuel_depot"].trait is Trait.EXPLOSION
    assert config.types["fuel_depot"].explosion_damage == 7


def test_shipped_data_map():
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    sectors = TacticalMap.from_config(config).sectors
    assert len(sectors) == 30
    counts = Counter(sector.type for sector in sectors)
    assert [
        counts[name]
        for name in ("air_defense", "fuel_depot", "generator", "bunker", "command_center")
    ] == [8, 10, 6, 5, 1]
    assert sum(config.types[sector.type].weight for sector in sectors) == 92
    for sector in sectors:
        hp = config.types[sector.type].hp
        assert sector.hp == sector.max_hp == hp
        assert sector.destroyed is False
        assert sector.id == f"x{sector.x}y{sector.y}"
    assert len({sector.id for sector in sectors}) == 30
    assert sectors[2].id == "x2y0" and sectors[2].type == "command_center"


@pytest.mark.parametrize(
    "block", ["campaign", "grid", "damage", "interception", "aiming", "types", "layout"]
)
def test_missing_top_level_block(block):
    with pytest.raises(ConfigError) as error:
        StrikeConfig.from_dict(removed([block]))
    assert "sectors.json" in str(error.value) and block in str(error.value)


def test_missing_bunker_hp():
    with pytest.raises(ConfigError) as error:
        StrikeConfig.from_dict(removed(["types", "bunker", "hp"]))
    assert "sectors.json" in str(error.value) and "types.bunker.hp" in str(error.value)


def test_missing_nested_key():
    with pytest.raises(ConfigError, match="interception.power_radius"):
        StrikeConfig.from_dict(removed(["interception", "power_radius"]))


def test_wrong_row_count():
    data = mutated(["layout"], [["command_center", "bunker"]])
    with pytest.raises(ConfigError, match="layout"):
        StrikeConfig.from_dict(data)


def test_wrong_row_length():
    data = mutated(["layout"], [["command_center"], ["bunker", "bunker"]])
    with pytest.raises(ConfigError, match=r"layout\[0\]"):
        StrikeConfig.from_dict(data)


def test_unknown_type():
    data = mutated(["layout"], [["command_center", "ghost"], ["bunker", "bunker"]])
    with pytest.raises(ConfigError, match=r"layout\[0\]\[1\]"):
        StrikeConfig.from_dict(data)


def test_zero_command_centers():
    data = mutated(["layout"], [["bunker", "bunker"], ["bunker", "bunker"]])
    with pytest.raises(ConfigError, match="command_center"):
        StrikeConfig.from_dict(data)


def test_two_command_centers():
    data = mutated(["layout"], [["command_center", "bunker"], ["bunker", "command_center"]])
    with pytest.raises(ConfigError, match="command_center"):
        StrikeConfig.from_dict(data)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (["types", "bunker", "hp"], 0),
        (["types", "bunker", "hp"], -5),
        (["types", "bunker", "weight"], 0),
        (["types", "bunker", "weight"], -1),
        (["types", "bunker", "armor"], 1.5),
        (["types", "bunker", "armor"], -0.1),
        (["types", "bunker", "interception_bonus"], -1),
        (["types", "bunker", "trait"], "mystery"),
        (["interception", "min_chance"], 0.9),
        (["interception", "unpowered_factor"], 2),
        (["interception", "coverage_radius"], -1),
        (["interception", "power_radius"], 1.5),
        (["interception", "base_chance"], -1),
        (["aiming", "sweep_time"], 0),
        (["aiming", "sweep_time"], -1),
        (["aiming", "window_cells"], 0),
        (["damage", "damage_per_power"], 0),
        (["damage", "splash_ratio"], -1),
        (["grid", "cols"], 0),
        (["grid", "rows"], 1.5),
        (["campaign", "tier_max"], -1),
        (["campaign", "max_lives"], 0),
        (["campaign", "mod_unlocked"], 1),
    ],
)
def test_invalid_values(path, value):
    with pytest.raises(ConfigError) as error:
        StrikeConfig.from_dict(mutated(path, value))
    assert "sectors.json" in str(error.value)
    assert path[-1] in str(error.value)


def test_explosion_requires_damage():
    with pytest.raises(ConfigError, match="explosion_damage"):
        StrikeConfig.from_dict(removed(["types", "fuel_depot", "explosion_damage"]))
