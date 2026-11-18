import pytest

from src.core.configs import ConfigLoader
from src.core.input import Action
from src.strike import interception, texts
from src.strike.config import StrikeConfig
from src.strike.forecast import best_support_target, breakdown, covering, forecast
from src.strike.map import TacticalMap
from tests.strike.test_scene import RUN_RESULT, build


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


@pytest.fixture
def tactical_map(config) -> TacticalMap:
    return TacticalMap.from_config(config)


def destroy(tactical_map: TacticalMap, *ids: str) -> None:
    for sector_id in ids:
        sector = tactical_map.sector(sector_id)
        sector.hp, sector.destroyed = 0.0, True


def test_command_center_breakdown_matches_the_chance(tactical_map, config):
    target = tactical_map.sector("x2y0")
    result = forecast(tactical_map, config, target, tier=4)
    assert result.chance == pytest.approx(0.7)
    assert result.lines == (
        texts.FORECAST_BASE.format(value="5%"),
        texts.FORECAST_POWERED.format(count=5, each="15%"),
        texts.FORECAST_TARGET_BONUS.format(value="10%"),
        texts.FORECAST_TIER.format(tier=4, value="20%"),
        texts.FORECAST_TOTAL.format(value=70),
    )
    assert set(result.covering_ids) == {"x1y0", "x3y0", "x1y1", "x2y1", "x3y1"}


def test_sector_without_air_defense_nearby(tactical_map, config):
    target = tactical_map.sector("x5y4")
    assert covering(tactical_map, config, target) == []
    assert texts.FORECAST_NO_AIR_DEFENSE in breakdown(tactical_map, config, target, tier=0)


def test_unpowered_air_defense_counts_half(tactical_map, config):
    target = tactical_map.sector("x0y4")  # covered by the air defense at x0y3
    for sector in tactical_map.sectors:
        if config.types[sector.type].trait.value == "power_supply":
            destroy(tactical_map, sector.id)
    lines = breakdown(tactical_map, config, target, tier=0)
    assert texts.FORECAST_UNPOWERED.format(count=1, each="7.5%") in lines
    assert interception.chance(tactical_map, config, target, 0) == pytest.approx(0.125)


def test_tier_zero_has_no_tier_line(tactical_map, config):
    lines = breakdown(tactical_map, config, tactical_map.sector("x1y0"), tier=0)
    assert not any("T0" in line for line in lines)


def test_lost_command_switches_air_defense_off(tactical_map, config):
    destroy(tactical_map, "x2y0")
    result = forecast(tactical_map, config, tactical_map.sector("x1y0"), tier=0)
    assert result.lines[1] == texts.FORECAST_COMMAND_LOST
    assert result.chance == pytest.approx(0.05)  # only the base chance is left
    assert result.covering_ids == ()


def test_tip_names_the_sector_that_lowers_the_chance_most(tactical_map, config):
    target = tactical_map.sector("x0y4")
    result = forecast(tactical_map, config, target, tier=2)
    assert result.tip_id == "x0y3"
    assert result.tip == texts.FORECAST_SUPPORT_TIP.format(label="ППО", chance=0)


def test_tip_can_point_at_a_generator(tactical_map, config):
    target = tactical_map.sector("x0y4")
    powering = [
        s for s in tactical_map.sectors
        if config.types[s.type].trait.value == "power_supply"
        and tactical_map.cheb(s, tactical_map.sector("x0y3")) <= 2
    ]
    destroy(tactical_map, *(s.id for s in powering[1:]))  # leave a single generator
    tactical_map.sector("x0y3").hp = 1  # keep the air defense alive
    chance = interception.chance(tactical_map, config, target, 0)
    best = best_support_target(tactical_map, config, target, 0, chance)
    assert best is not None and best[1].type in ("air_defense", "generator")


def test_no_tip_when_nothing_helps(tactical_map, config):
    assert forecast(tactical_map, config, tactical_map.sector("x5y4"), tier=4).tip is None


def test_forecast_does_not_change_the_map(tactical_map, config):
    before = [(s.id, s.destroyed, s.hp) for s in tactical_map.sectors]
    forecast(tactical_map, config, tactical_map.sector("x2y0"), tier=1)
    assert [(s.id, s.destroyed, s.hp) for s in tactical_map.sectors] == before


def test_strike_snapshot_explains_the_cursor_then_the_target():
    manager, scene = build(run_result=dict(RUN_RESULT))
    snap = scene.snapshot()
    assert snap["legend"] == list(texts.FORECAST_LEGEND)
    assert snap["explanation"]["chance"] == snap["forecast"][snap["cursor_id"]]
    manager.handle_input({Action.CONFIRM}, 0)
    assert scene.snapshot()["explanation"]["chance"] == snap["forecast"][scene.target_id]


def test_report_phase_has_no_explanation():
    _, scene = build(destroyed=[sector_id for sector_id in _all_ids()])
    assert scene.snapshot()["explanation"] is None


def _all_ids():
    return [s.id for s in build()[1].state.tactical_map.sectors]
