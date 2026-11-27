import pytest

from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.session import GameSession
from src.fall.run_result import RunResult
from src.strike import texts
from src.strike.config import StrikeConfig
from src.strike.insight import destroy_effect, insight, preview_strike
from src.strike.map import TacticalMap
from tests.strike.test_scene import RUN_RESULT, build

STEP = 1 / 60


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


@pytest.fixture
def tactical_map(config) -> TacticalMap:
    return TacticalMap.from_config(config)


def run(power: float, tier: int = 2) -> RunResult:
    return RunResult(tier=tier, xp=0, stars=0, depth=0, power=power, lives_left=3, mode="normal")


def test_preview_leaves_the_real_map_untouched(tactical_map, config):
    report = preview_strike(tactical_map, config, tactical_map.sector("x4y0"), run(5000))
    assert report.destroyed and report.intercepted is False
    assert not any(sector.destroyed for sector in tactical_map.sectors)


def test_weak_strike_leaves_the_target_standing(tactical_map, config):
    result = insight(tactical_map, config, tactical_map.sector("x2y0"), run(1200))
    assert result.title == "КЦ"
    assert result.facts == (texts.INSIGHT_HP.format(hp=2250, max_hp=2250),)
    assert result.strike[0] == texts.INSIGHT_DAMAGE.format(damage=1200)
    assert result.strike[1] == texts.INSIGHT_SURVIVES.format(hp=1050)
    assert result.destroy == texts.INSIGHT_EFFECTS["command"]


def test_overkill_counts_only_the_hp_taken(tactical_map, config):
    result = insight(tactical_map, config, tactical_map.sector("x2y1"), run(1200))
    assert result.strike[:2] == (
        texts.INSIGHT_DAMAGE.format(damage=450),
        texts.INSIGHT_KILLS,
    )


def test_chain_reactions_are_listed(tactical_map, config):
    result = insight(tactical_map, config, tactical_map.sector("x2y2"), run(4000))
    assert any(line.startswith(texts.INSIGHT_CHAIN.split("{")[0]) for line in result.strike)
    assert result.strike[-1].startswith("Руйнування: +")


def test_bunker_mentions_armor(tactical_map, config):
    facts = insight(tactical_map, config, tactical_map.sector("x0y0"), run(100)).facts
    assert texts.INSIGHT_ARMOR.format(armor=75) in facts


@pytest.mark.parametrize(
    ("sector_id", "expected"),
    [
        ("x2y1", texts.INSIGHT_EFFECTS["power_supply"].format(count=4)),
        ("x4y0", texts.INSIGHT_EFFECTS["explosion"].format(damage=600)),
        ("x0y0", texts.INSIGHT_EFFECTS["none"]),
        ("x2y0", texts.INSIGHT_EFFECTS["command"]),
    ],
)
def test_destroy_effects(tactical_map, config, sector_id, expected):
    assert destroy_effect(tactical_map, config, tactical_map.sector(sector_id), 2) == expected


def test_air_defense_effect_counts_the_sectors_it_protects(tactical_map, config):
    effect = destroy_effect(tactical_map, config, tactical_map.sector("x1y0"), 0)
    count = int(effect.split("для ")[1].split()[0])
    assert count > 0
    assert not tactical_map.sector("x1y0").destroyed


def test_strike_snapshot_carries_the_insight():
    _, scene = build(run_result=dict(RUN_RESULT))
    assert scene.snapshot()["insight"]["title"]


def test_select_moves_the_cursor_only_while_selecting():
    manager, scene = build(run_result=dict(RUN_RESULT))
    scene.select("x2y0")
    assert scene.cursor_id == "x2y0"
    scene.select("nope")
    assert scene.cursor_id == "x2y0"
    manager.handle_input({Action.CONFIRM}, 0)
    scene.select("x0y0")
    assert scene.target_id == "x2y0" and scene.cursor_id == "x2y0"


def test_destroyed_sectors_cannot_be_selected():
    _, scene = build(destroyed=["x3y3"], run_result=dict(RUN_RESULT))
    scene.select("x3y3")
    assert scene.cursor_id != "x3y3"


def test_mouse_messages_drive_the_strike():
    session = GameSession(seed=1)
    session.scenes.switch("strike", run_result=dict(RUN_RESULT))
    session.handle_message({"type": "select", "sector_id": "x2y0"})
    session.handle_message({"type": "select", "sector_id": 5})
    assert session.scenes.current.cursor_id == "x2y0"
    session.handle_message({"type": "fire"})
    assert session.advance(STEP)["phase"] == "aim_x"


def test_select_outside_the_strike_is_ignored():
    session = GameSession(seed=1)
    session.handle_message({"type": "select", "sector_id": "x2y0"})
    assert session.advance(STEP)["scene"] == "menu"
