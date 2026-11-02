import pytest

from src.fall.run_result import RunResult
from src.strike import interception, traits
from src.strike.config import StrikeConfig, Trait
from src.strike.map import TacticalMap
from src.strike.resolution import resolve_strike


class FixedRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


NEVER = FixedRng(0.999)


def type_block(hp, trait="none", armor=0.0, weight=1, explosion_damage=None, bonus=0.0):
    block = {
        "label": "T",
        "hp": hp,
        "weight": weight,
        "armor": armor,
        "interception_bonus": bonus,
        "trait": trait,
    }
    if explosion_damage is not None:
        block["explosion_damage"] = explosion_damage
    return block


def build(
    overrides=None,
    cols=5,
    rows=5,
    ratio=0.0,
    explosion=800,
    command_at=None,
    extra_types=None,
    **interception_kw,
):
    command_at = command_at or (cols - 1, rows - 1)
    layout = [["plain"] * cols for _ in range(rows)]
    layout[command_at[1]][command_at[0]] = "command_center"
    for (x, y), name in (overrides or {}).items():
        layout[y][x] = name
    data = {
        "campaign": {"tier_max": 2, "max_lives": 3, "mod_unlocked": False},
        "grid": {"cols": cols, "rows": rows},
        "damage": {"damage_per_power": 1.0, "splash_ratio": ratio},
        "interception": {
            "base_chance": 0.0,
            "coverage_per_air_defense": 0.2,
            "coverage_radius": 1,
            "tier_reduction": 0.0,
            "min_chance": 0.0,
            "max_chance": 1.0,
            "power_radius": 1,
            "unpowered_factor": 0.5,
            **interception_kw,
        },
        "aiming": {"window_cells": 2.0, "sweep_time": 1.0},
        "types": {
            "plain": type_block(900),
            "bunker": type_block(2500, armor=0.75),
            "depot": type_block(600, "explosion", explosion_damage=explosion),
            "weak_depot": type_block(100, "explosion", explosion_damage=explosion),
            "air_defense": type_block(900, "air_cover"),
            "generator": type_block(100, "power_supply"),
            "command_center": type_block(600, "command", weight=10),
            **(extra_types or {}),
        },
        "layout": layout,
    }
    config = StrikeConfig.from_dict(data)
    return TacticalMap.from_config(config), config


def run(power=600.0, tier=0):
    return RunResult(
        tier=tier, xp=0.0, stars=0, depth=0.0, power=power, lives_left=1, mode="normal"
    )


def strike(tactical_map, config, impact, power=600.0, target=None, rng=NEVER, tier=0):
    return resolve_strike(
        tactical_map, target or impact, impact, run(power, tier), config, rng
    )


def hit_ids(report, source):
    return [hit["id"] for hit in report.hits if hit["source"] == source]


def trait_ids(report):
    return [event["id"] for event in report.traits]


def test_sector_brought_to_zero_fires_its_trait_once():
    tactical_map, config = build()
    report = strike(tactical_map, config, "x2y2", power=900.0)
    assert report.destroyed == ["x2y2"]
    assert report.traits == [
        {"id": "x2y2", "trait": "none", "event": "destroyed"}
    ]


def test_bunker_reports_trait_none_without_other_effect():
    tactical_map, config = build({(2, 2): "bunker"})
    report = strike(tactical_map, config, "x2y2", power=2500.0)
    assert report.traits == [{"id": "x2y2", "trait": "none", "event": "destroyed"}]
    assert report.hits == [
        {"id": "x2y2", "damage": 2500.0, "hp_after": 0.0, "source": "direct"}
    ]


def test_surviving_sector_fires_nothing():
    tactical_map, config = build({(2, 2): "depot"})
    report = strike(tactical_map, config, "x2y2", power=599.0)
    assert report.destroyed == [] and report.traits == []


def test_sector_hit_again_after_destruction_never_fires_twice():
    tactical_map, config = build()
    first = strike(tactical_map, config, "x2y2", power=900.0)
    second = strike(tactical_map, config, "x2y2", power=900.0)
    assert trait_ids(first) == ["x2y2"]
    assert second.traits == [] and second.destroyed == [] and second.hits == []


def test_sector_reached_again_by_splash_never_fires_twice():
    tactical_map, config = build({(1, 1): "plain"}, ratio=1.0)
    tactical_map.sector("x1y1").hp = 10.0
    first = strike(tactical_map, config, "x2y2", power=800.0)
    assert "x1y1" in first.destroyed and trait_ids(first).count("x1y1") == 1
    second = strike(tactical_map, config, "x2y2", power=800.0)
    assert "x1y1" not in trait_ids(second)
    assert "x1y1" not in [hit["id"] for hit in second.hits]


def test_fire_trait_returns_none_for_a_sector_that_already_fired():
    tactical_map, config = build()
    sector = tactical_map.sector("x0y0")
    sector.hp, sector.destroyed = 0.0, True
    context = traits.TraitContext(tactical_map, config, lambda *args: False)
    assert traits.fire_trait(context, sector) is not None
    assert traits.fire_trait(context, sector) is None


def test_depot_explosion_splits_damage_with_source_explosion():
    tactical_map, config = build({(2, 2): "depot"}, explosion=800)
    report = strike(tactical_map, config, "x2y2", power=600.0)
    explosion = [hit for hit in report.hits if hit["source"] == "explosion"]
    assert len(explosion) == 8
    assert all(hit["damage"] == pytest.approx(100.0) for hit in explosion)
    assert [hit["id"] for hit in explosion] == [
        "x1y1", "x2y1", "x3y1", "x1y2", "x3y2", "x1y3", "x2y3", "x3y3"
    ]
    assert tactical_map.sector("x1y1").hp == pytest.approx(800.0)
    assert report.traits == [
        {"id": "x2y2", "trait": "explosion", "event": "explosion", "damage": 800}
    ]


def test_explosion_on_corner_and_edge_splits_by_three_and_five():
    tactical_map, config = build({(0, 0): "depot", (2, 0): "depot"}, explosion=600)
    corner = strike(tactical_map, config, "x0y0")
    assert {h["damage"] for h in corner.hits if h["source"] == "explosion"} == {200.0}
    edge = strike(tactical_map, config, "x2y0")
    shares = [h["damage"] for h in edge.hits if h["source"] == "explosion"]
    assert len(shares) == 5
    assert all(share == pytest.approx(120.0) for share in shares)


def test_explosion_damage_is_cut_by_armor_and_wasted_on_destroyed_neighbors():
    tactical_map, config = build({(2, 2): "depot", (1, 1): "bunker"}, explosion=800)
    wasted = tactical_map.sector("x3y3")
    wasted.hp, wasted.destroyed = 0.0, True
    report = strike(tactical_map, config, "x2y2")
    by_id = {hit["id"]: hit for hit in report.hits if hit["source"] == "explosion"}
    assert by_id["x1y1"]["damage"] == pytest.approx(25.0)
    assert "x3y3" not in by_id
    assert wasted.hp == 0.0


def test_chain_depot_destroys_next_depot_and_second_explosion_fires_once():
    tactical_map, config = build(
        {(2, 2): "depot", (3, 2): "depot"}, explosion=800
    )
    tactical_map.sector("x3y2").hp = 100.0
    report = strike(tactical_map, config, "x2y2")
    assert report.destroyed == ["x2y2", "x3y2"]
    assert trait_ids(report) == ["x2y2", "x3y2"]
    assert len(set(report.destroyed)) == len(report.destroyed)
    assert hit_ids(report, "direct") == ["x2y2"]
    assert [hit["id"] for hit in report.hits].count("x2y2") == 1
    assert report.hits[-1]["source"] == "explosion"


def test_chain_reaching_already_destroyed_sector_wastes_share_and_fires_nothing():
    tactical_map, config = build(
        {(2, 2): "depot", (3, 2): "depot", (1, 2): "depot"}, explosion=800
    )
    tactical_map.sector("x3y2").hp = 100.0
    dead = tactical_map.sector("x1y2")
    dead.hp, dead.destroyed = 0.0, True
    report = strike(tactical_map, config, "x2y2")
    assert report.destroyed == ["x2y2", "x3y2"]
    assert trait_ids(report) == ["x2y2", "x3y2"]
    assert "x1y2" not in [hit["id"] for hit in report.hits]
    assert dead.hp == 0.0


def test_chain_of_three_depots_destroys_in_fifo_order():
    tactical_map, config = build(
        {(1, 1): "weak_depot", (2, 1): "weak_depot", (3, 1): "weak_depot", (2, 2): "depot"},
        explosion=800,
    )
    report = strike(tactical_map, config, "x2y2")
    assert report.destroyed[0] == "x2y2"
    assert report.destroyed[1:4] == ["x1y1", "x2y1", "x3y1"]
    assert trait_ids(report)[:4] == ["x2y2", "x1y1", "x2y1", "x3y1"]
    assert len(set(trait_ids(report))) == len(trait_ids(report))


def test_explosion_destroys_command_center_which_reports_command_lost():
    tactical_map, config = build({(2, 2): "depot"}, command_at=(3, 3), explosion=800)
    tactical_map.sector("x3y3").hp = 50.0
    report = strike(tactical_map, config, "x2y2")
    assert "x3y3" in report.destroyed
    events = {event["id"]: event for event in report.traits}
    assert events["x3y3"]["event"] == "command_lost"


def power_layout(**kwargs):
    return build(
        {(2, 2): "air_defense", (1, 2): "generator", **kwargs.pop("extra", {})},
        base_chance=0.0,
        **kwargs,
    )


def test_destroyed_generator_lists_air_defense_left_unpowered():
    tactical_map, config = power_layout()
    target = tactical_map.sector("x2y3")
    full = interception.chance(tactical_map, config, target, 0)
    report = strike(tactical_map, config, "x1y2", power=100.0)
    assert report.traits == [
        {"id": "x1y2", "trait": "power_supply", "event": "power_lost", "unpowered": ["x2y2"]}
    ]
    reduced = interception.chance(tactical_map, config, target, 0)
    assert full == pytest.approx(0.2)
    assert reduced == pytest.approx(0.1)


def test_second_generator_in_range_gives_empty_list_and_full_contribution():
    tactical_map, config = power_layout(extra={(3, 2): "generator"})
    target = tactical_map.sector("x2y3")
    report = strike(tactical_map, config, "x1y2", power=100.0)
    assert report.traits[0]["unpowered"] == []
    assert interception.chance(tactical_map, config, target, 0) == pytest.approx(0.2)


def test_generator_destroyed_in_earlier_strike_no_longer_powers_air_defense():
    tactical_map, config = power_layout(extra={(3, 2): "generator"})
    first = strike(tactical_map, config, "x1y2", power=100.0)
    assert first.traits[0]["unpowered"] == []
    second = strike(tactical_map, config, "x3y2", power=100.0)
    assert second.traits == [
        {"id": "x3y2", "trait": "power_supply", "event": "power_lost", "unpowered": ["x2y2"]}
    ]
    target = tactical_map.sector("x2y3")
    assert interception.chance(tactical_map, config, target, 0) == pytest.approx(0.1)


def test_generator_out_of_range_of_air_defense_lists_nothing():
    tactical_map, config = power_layout(extra={(4, 0): "generator"})
    report = strike(tactical_map, config, "x4y0", power=100.0)
    assert report.traits[0]["unpowered"] == []


def test_destroyed_air_defense_is_not_listed_as_unpowered():
    tactical_map, config = power_layout()
    air = tactical_map.sector("x2y2")
    air.hp, air.destroyed = 0.0, True
    report = strike(tactical_map, config, "x1y2", power=100.0)
    assert report.traits[0]["unpowered"] == []


def test_two_generators_destroyed_in_one_strike_list_air_defense_once():
    tactical_map, config = build(
        {(0, 0): "air_defense", (1, 0): "generator", (0, 1): "generator"}, ratio=1.0
    )
    report = strike(tactical_map, config, "x1y1", power=1000.0)
    events = [event for event in report.traits if event["trait"] == "power_supply"]
    assert [event["id"] for event in events] == ["x1y0", "x0y1"]
    listed = [air for event in events for air in event["unpowered"]]
    assert listed == ["x0y0"]


def test_destroyed_air_defense_reports_air_cover_lost():
    tactical_map, config = build({(2, 2): "air_defense"})
    report = strike(tactical_map, config, "x2y2", power=900.0)
    assert report.traits == [
        {"id": "x2y2", "trait": "air_cover", "event": "air_cover_lost"}
    ]


def test_command_center_reports_command_lost_and_coverage_goes_to_zero():
    tactical_map, config = build(
        {(2, 2): "air_defense"}, command_at=(0, 0), base_chance=0.1, unpowered_factor=1.0
    )
    target = tactical_map.sector("x2y3")
    assert interception.chance(tactical_map, config, target, 0) == pytest.approx(0.3)
    report = strike(tactical_map, config, "x0y0", power=600.0)
    assert report.traits == [
        {"id": "x0y0", "trait": "command", "event": "command_lost"}
    ]
    assert interception.chance(tactical_map, config, target, 0) == pytest.approx(0.1)


def test_command_center_destroyed_before_any_air_defense_keeps_coverage_zero():
    tactical_map, config = build(
        {(2, 2): "air_defense"}, command_at=(0, 0), base_chance=0.1, unpowered_factor=1.0
    )
    target = tactical_map.sector("x2y3")
    strike(tactical_map, config, "x0y0", power=600.0)
    assert not tactical_map.sector("x2y2").destroyed
    later = strike(tactical_map, config, "x2y2", power=900.0)
    assert [event["event"] for event in later.traits] == ["air_cover_lost"]
    assert interception.chance(tactical_map, config, target, 0) == pytest.approx(0.1)


def test_command_lost_is_reported_without_any_air_defense_present():
    tactical_map, config = build(command_at=(0, 0))
    report = strike(tactical_map, config, "x0y0", power=600.0)
    assert [event["event"] for event in report.traits] == ["command_lost"]


def test_every_trait_member_is_a_key_of_the_single_handler_mapping():
    assert set(traits.TRAIT_HANDLERS) == set(Trait)
    assert all(callable(handler) for handler in traits.TRAIT_HANDLERS.values())


def test_new_sector_type_with_existing_trait_fires_that_traits_handler():
    extra = {"silo": type_block(100, "explosion", explosion_damage=400)}
    tactical_map, config = build({(2, 2): "silo"}, extra_types=extra)
    report = strike(tactical_map, config, "x2y2", power=100.0)
    assert report.traits[0]["trait"] == "explosion"
    assert len(hit_ids(report, "explosion")) == 8
    assert tactical_map.sector("x1y1").hp == pytest.approx(850.0)


def test_dispatch_goes_through_the_mapping_by_trait_key(monkeypatch):
    calls = []

    def recording(context, sector):
        calls.append(sector.id)
        return traits.TraitOutcome({"id": sector.id, "trait": "none", "event": "custom"})

    monkeypatch.setattr(traits, "TRAIT_HANDLERS", {Trait.NONE: recording})
    tactical_map, config = build()
    report = strike(tactical_map, config, "x2y2", power=900.0)
    assert calls == ["x2y2"]
    assert report.traits == [{"id": "x2y2", "trait": "none", "event": "custom"}]
