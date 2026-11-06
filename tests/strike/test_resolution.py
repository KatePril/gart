import json
import random

import pytest

from src.fall.run_result import RunResult
from src.strike import interception
from src.strike.config import StrikeConfig
from src.strike.map import TacticalMap, destruction_percent
from src.strike.resolution import (
    StrikeReport,
    direct_damage,
    no_strike_report,
    resolve_strike,
    splash_pool,
)


class FixedRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


NEVER = FixedRng(0.999)


def type_block(hp, weight=1, armor=0.0, trait="none", bonus=0.0):
    return {
        "label": "T",
        "hp": hp,
        "weight": weight,
        "armor": armor,
        "interception_bonus": bonus,
        "trait": trait,
    }


def build(
    overrides=None,
    cols=5,
    rows=5,
    ratio=0.5,
    dpp=1.0,
    base_chance=0.0,
    command_bonus=0.0,
    **interception_kw,
):
    overrides = overrides or {}
    layout = [["plain"] * cols for _ in range(rows)]
    layout[rows - 1][cols - 1] = "command_center"
    for (x, y), name in overrides.items():
        layout[y][x] = name
    data = {
        "campaign": {"tier_max": 2, "max_lives": 3, "mod_unlocked": False},
        "grid": {"cols": cols, "rows": rows},
        "damage": {"damage_per_power": dpp, "splash_ratio": ratio},
        "interception": {
            "base_chance": base_chance,
            "coverage_per_air_defense": 0.0,
            "coverage_radius": 1,
            "tier_reduction": 0.0,
            "min_chance": 0.0,
            "max_chance": 1.0,
            "power_radius": 1,
            "unpowered_factor": 1.0,
            **interception_kw,
        },
        "aiming": {"window_cells": 2.0, "sweep_time": 1.0},
        "types": {
            "plain": type_block(900),
            "bunker": type_block(2500, armor=0.75),
            "command_center": type_block(6000, weight=10, trait="command", bonus=command_bonus),
        },
        "layout": layout,
    }
    config = StrikeConfig.from_dict(data)
    return TacticalMap.from_config(config), config


def result(power=600.0, tier=0):
    return RunResult(
        tier=tier, xp=0.0, stars=0, depth=0.0, power=power, lives_left=1, mode="normal"
    )


def strike(tactical_map, config, impact, target=None, power=600.0, tier=0, rng=NEVER):
    return resolve_strike(
        tactical_map, target or impact, impact, result(power, tier), config, rng
    )


def hits_by_id(report):
    return {hit["id"]: hit for hit in report.hits}


def test_interior_direct_hit_and_even_splash_to_eight_neighbors():
    tactical_map, config = build()
    report = strike(tactical_map, config, "x2y2")
    assert tactical_map.sector("x2y2").hp == pytest.approx(300.0)
    neighbors = tactical_map.neighbors(tactical_map.sector("x2y2"))
    assert len(neighbors) == 8
    for neighbor in neighbors:
        assert neighbor.hp == pytest.approx(900 - 37.5)
    assert len(report.hits) == 9
    assert report.hits[0] == {"id": "x2y2", "damage": 600.0, "hp_after": 300.0, "source": "direct"}
    assert [hit["id"] for hit in report.hits[1:]] == [
        "x1y1", "x2y1", "x3y1", "x1y2", "x3y2", "x1y3", "x2y3", "x3y3"
    ]
    assert all(hit["source"] == "splash" for hit in report.hits[1:])


def test_corner_splits_splash_by_three():
    tactical_map, config = build()
    strike(tactical_map, config, "x0y0")
    assert tactical_map.sector("x1y0").hp == pytest.approx(900 - 100.0)
    assert tactical_map.sector("x0y1").hp == pytest.approx(800.0)
    assert tactical_map.sector("x1y1").hp == pytest.approx(800.0)
    assert tactical_map.sector("x2y0").hp == 900


def test_edge_splits_splash_by_five():
    tactical_map, config = build()
    report = strike(tactical_map, config, "x2y0")
    splash = [hit for hit in report.hits if hit["source"] == "splash"]
    assert len(splash) == 5
    assert all(hit["damage"] == pytest.approx(60.0) for hit in splash)


@pytest.mark.parametrize("cell", ["x0y0", "x2y0", "x2y2", "x0y2"])
def test_total_splash_never_exceeds_pool(cell):
    tactical_map, config = build()
    report = strike(tactical_map, config, cell)
    total = sum(hit["damage"] for hit in report.hits if hit["source"] == "splash")
    assert total <= splash_pool(result(), config) + 1e-9


def test_bunker_takes_quarter_of_splash_but_full_direct_hit():
    tactical_map, config = build({(1, 1): "bunker", (2, 2): "bunker"})
    strike(tactical_map, config, "x2y2")
    assert tactical_map.sector("x2y2").hp == pytest.approx(2500 - 600.0)
    assert tactical_map.sector("x1y1").hp == pytest.approx(2500 - 37.5 * 0.25)
    assert tactical_map.sector("x2y1").hp == pytest.approx(900 - 37.5)


def test_destroyed_neighbor_share_is_wasted_and_hp_stays_zero():
    tactical_map, config = build()
    neighbor = tactical_map.sector("x1y1")
    neighbor.hp, neighbor.destroyed = 0.0, True
    report = strike(tactical_map, config, "x2y2")
    assert neighbor.hp == 0.0 and neighbor.destroyed
    assert "x1y1" not in hits_by_id(report)
    assert tactical_map.sector("x2y1").hp == pytest.approx(900 - 37.5)


def test_destroyed_impact_cell_wastes_direct_but_splash_applies():
    tactical_map, config = build()
    impact = tactical_map.sector("x2y2")
    impact.hp, impact.destroyed = 0.0, True
    report = strike(tactical_map, config, "x2y2")
    assert impact.hp == 0.0
    assert report.direct_damage == 0.0
    assert isinstance(report.direct_damage, float)
    assert isinstance(report.to_dict()["direct_damage"], float)
    assert "x2y2" not in hits_by_id(report)
    assert len(report.hits) == 8
    assert all(hit["source"] == "splash" for hit in report.hits)
    assert report.destroyed == []


def test_impact_on_destroyed_neighbor_of_target_wastes_direct_hit():
    tactical_map, config = build()
    neighbor = tactical_map.sector("x3y2")
    neighbor.hp, neighbor.destroyed = 0.0, True
    report = strike(tactical_map, config, "x3y2", target="x2y2")
    assert report.target_id == "x2y2" and report.impact_id == "x3y2"
    assert "x3y2" not in hits_by_id(report)
    assert report.direct_damage == 0.0
    assert all(hit["source"] == "splash" for hit in report.hits)
    assert tactical_map.sector("x2y2").hp == pytest.approx(900 - 37.5)


def test_regular_strike_reports_dealt_direct_damage():
    tactical_map, config = build()
    report = strike(tactical_map, config, "x2y2")
    direct = [hit for hit in report.hits if hit["source"] == "direct"]
    assert len(direct) == 1
    assert report.direct_damage == 600.0
    assert report.direct_damage == direct[0]["damage"]


def test_chance_comes_from_target_not_impact_cell():
    tactical_map, config = build(
        {(2, 2): "command_center", (4, 4): "plain"}, base_chance=0.2, command_bonus=0.3
    )
    report = strike(tactical_map, config, "x3y2", target="x2y2")
    target = tactical_map.sector("x2y2")
    impact = tactical_map.sector("x3y2")
    target_chance = interception.chance(tactical_map, config, target, 0)
    impact_chance = interception.chance(tactical_map, config, impact, 0)
    assert target_chance == pytest.approx(0.5)
    assert impact_chance == pytest.approx(0.2)
    assert report.chance == target_chance
    assert report.chance != impact_chance


def test_exact_zero_hp_is_destroyed():
    tactical_map, config = build()
    tactical_map.sector("x2y2").hp = 600.0
    report = strike(tactical_map, config, "x2y2")
    impact = tactical_map.sector("x2y2")
    assert impact.hp == 0.0 and impact.destroyed
    assert report.destroyed == ["x2y2"]
    assert report.hits[0]["hp_after"] == 0.0


def test_overkill_clamps_to_zero_and_records_applied_damage():
    tactical_map, config = build()
    report = strike(tactical_map, config, "x2y2", power=5000.0)
    impact = tactical_map.sector("x2y2")
    assert impact.hp == 0.0 and impact.destroyed
    assert report.direct_damage == 5000.0
    assert report.hits[0]["damage"] == 5000.0
    assert report.hits[0]["hp_after"] == 0.0


def test_destruction_order_follows_hit_order_row_major_neighbors():
    tactical_map, config = build()
    for sector in tactical_map.neighbors(tactical_map.sector("x2y2")):
        sector.hp = 10.0
    report = strike(tactical_map, config, "x2y2", power=5000.0)
    assert report.destroyed == [
        "x2y2", "x1y1", "x2y1", "x3y1", "x1y2", "x3y2", "x1y3", "x2y3", "x3y3"
    ]


def test_zero_splash_ratio_deals_no_splash():
    tactical_map, config = build(ratio=0.0)
    report = strike(tactical_map, config, "x2y2")
    assert [hit["source"] for hit in report.hits] == ["direct"]
    assert tactical_map.sector("x1y1").hp == 900


def test_cell_with_all_neighbors_destroyed_deals_no_splash():
    tactical_map, config = build()
    for sector in tactical_map.neighbors(tactical_map.sector("x2y2")):
        sector.hp, sector.destroyed = 0.0, True
    report = strike(tactical_map, config, "x2y2")
    assert [hit["source"] for hit in report.hits] == ["direct"]


def test_single_cell_grid_has_no_neighbors_and_no_splash():
    tactical_map, config = build({}, cols=1, rows=1)
    report = strike(tactical_map, config, "x0y0", power=100.0)
    assert [hit["id"] for hit in report.hits] == ["x0y0"]


def test_intercepted_strike_changes_nothing():
    tactical_map, config = build(base_chance=1.0)
    before = [(s.hp, s.destroyed) for s in tactical_map.sectors]
    report = strike(tactical_map, config, "x2y2", rng=FixedRng(0.0))
    assert report.intercepted is True
    assert report.hits == [] and report.destroyed == [] and report.traits == []
    assert report.direct_damage == 0.0
    assert report.destruction_after == report.destruction_before
    assert [(s.hp, s.destroyed) for s in tactical_map.sectors] == before


def test_roll_equal_to_chance_is_not_intercepted():
    tactical_map, config = build(base_chance=0.5)
    report = strike(tactical_map, config, "x2y2", rng=FixedRng(0.5))
    assert report.chance == 0.5
    assert report.intercepted is False
    assert report.hits


def test_rolled_exactly_once_per_strike():
    tactical_map, config = build()
    rng = random.Random(3)
    probe = random.Random(3)
    strike(tactical_map, config, "x2y2", rng=rng)
    probe.random()
    assert rng.getstate() == probe.getstate()


def test_direct_damage_scales_with_power_and_damage_per_power():
    tactical_map, config = build(dpp=2.0)
    report = strike(tactical_map, config, "x2y2", power=100.0)
    assert report.direct_damage == 200.0 == direct_damage(result(100.0), config)
    assert report.hits[0]["damage"] == 200.0
    assert splash_pool(result(100.0), config) == 100.0


def test_tier_changes_chance_and_power_changes_damage():
    tactical_map, config = build(base_chance=0.5, tier_reduction=0.1)
    low = strike(tactical_map, config, "x2y2", tier=0, rng=FixedRng(0.45))
    high = strike(tactical_map, config, "x2y2", tier=2, rng=FixedRng(0.45))
    assert low.chance == pytest.approx(0.5) and low.intercepted is True
    assert high.chance == pytest.approx(0.3) and high.intercepted is False
    weak_map, _ = build()
    strong_map, _ = build()
    weak = strike(weak_map, config, "x2y2", power=100.0)
    strong = strike(strong_map, config, "x2y2", power=500.0)
    assert strong.direct_damage > weak.direct_damage


def test_destruction_before_and_after_match_destruction_percent():
    tactical_map, config = build()
    before = destruction_percent(tactical_map, config.types)
    report = strike(tactical_map, config, "x2y2", power=5000.0)
    assert report.destruction_before == before == 0.0
    assert report.destruction_after == destruction_percent(tactical_map, config.types)
    assert report.destruction_after > 0.0


def test_destroying_every_sector_gives_hundred_percent():
    tactical_map, config = build(cols=2, rows=2)
    report = strike(tactical_map, config, "x0y0", power=100000.0)
    assert len(report.destroyed) == 4
    assert report.destruction_after == 100.0


def test_report_is_json_serializable_and_complete():
    tactical_map, config = build()
    data = strike(tactical_map, config, "x2y2").to_dict()
    json.dumps(data)
    assert data["target_id"] == "x2y2" and data["impact_id"] == "x2y2"
    assert data["traits"] == []
    assert isinstance(data["hits"], list)


def test_to_dict_copies_lists():
    report = StrikeReport("a", "a", 0.1, False, 1.0, 0.0, 0.0, hits=[{"id": "a"}])
    data = report.to_dict()
    data["hits"].append({"id": "b"})
    data["destroyed"].append("b")
    assert report.hits == [{"id": "a"}] and report.destroyed == []


def test_no_strike_report_has_empty_outcome():
    tactical_map, config = build(cols=1, rows=1)
    tactical_map.sector("x0y0").destroyed = True
    report = no_strike_report(tactical_map, config)
    assert report.target_id is None and report.chance is None
    assert report.destruction_before == report.destruction_after == 100.0


def test_seeded_sequence_never_raises_hp_or_revives():
    tactical_map, config = build(
        {(1, 1): "bunker", (3, 3): "bunker"}, base_chance=0.3, tier_reduction=0.05
    )
    rng = random.Random(2024)
    picker = random.Random(7)
    destroyed_seen = set()
    previous = {s.id: s.hp for s in tactical_map.sectors}
    for _ in range(200):
        already = set(destroyed_seen)
        target = picker.choice(tactical_map.sectors)
        impact = picker.choice([target, *tactical_map.neighbors(target)])
        power = picker.choice([50.0, 300.0, 900.0, 3000.0])
        report = strike(
            tactical_map, config, impact.id, target=target.id, power=power,
            tier=picker.randint(0, 4), rng=rng,
        )
        for sector in tactical_map.sectors:
            assert 0.0 <= sector.hp <= sector.max_hp
            assert sector.hp <= previous[sector.id]
            if sector.id in destroyed_seen:
                assert sector.destroyed and sector.hp == 0.0
            if sector.destroyed:
                assert sector.hp == 0.0
                destroyed_seen.add(sector.id)
            previous[sector.id] = sector.hp
        assert len(set(report.destroyed)) == len(report.destroyed)
        assert not set(report.destroyed) & already
    assert destroyed_seen
