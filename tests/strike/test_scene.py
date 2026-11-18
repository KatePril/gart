import importlib.util
import json
import random
from dataclasses import replace

import pytest

from src.campaign.state import CampaignState
from src.core.input import Action
from src.core.scenes import Scene, SceneManager
from src.core.session import GameSession
from src.strike import interception, texts
from src.strike.regions import regions_for
from src.strike.scene import RUN_RESULT_KEYS, RunResultError, StrikeScene
from tests.fall.test_run_flow import STEP, fly_to_gate, start_fall

RUN_RESULT = {
    "tier": 2,
    "xp": 150.0,
    "stars": 3,
    "depth": 900.0,
    "power": 300.0,
    "lives_left": 2,
    "mode": "normal",
}


class HubProbe(Scene):
    name = "hub"


def build(destroyed=(), run_result=None, state=None, window_cells=None, rng=None):
    scene = StrikeScene(state=state, rng=rng)
    if window_cells is not None:
        aiming = replace(scene.config.aiming, window_cells=window_cells)
        scene.config = replace(scene.config, aiming=aiming)
    manager = SceneManager()
    manager.register(HubProbe())
    manager.register(scene)
    for sector_id in destroyed:
        scene.state.tactical_map.sector(sector_id).destroyed = True
    manager.switch("strike", run_result=run_result or dict(RUN_RESULT))
    return manager, scene


def press(manager, *actions, axis=0):
    manager.handle_input(set(actions), axis)


def all_ids():
    return [sector.id for sector in StrikeScene().state.tactical_map.sectors]


def sweep(scene, seconds):
    steps = 60
    for _ in range(steps):
        scene.update(seconds / steps)


def tap_space(session):
    session.input.key_down("Space")
    session.advance(STEP)
    session.input.key_up("Space")


def test_entry_starts_in_select_on_first_sector():
    _, scene = build()
    snap = scene.snapshot()
    assert snap["phase"] == "select"
    assert snap["cursor_id"] == "x0y0"
    assert snap["target_id"] is None


def test_entry_cursor_skips_destroyed_first_sectors():
    _, scene = build(destroyed=("x0y0", "x1y0"))
    assert scene.snapshot()["cursor_id"] == "x2y0"


def test_right_and_left_step_and_wrap():
    manager, scene = build()
    ids = all_ids()
    press(manager, Action.RIGHT)
    assert scene.cursor_id == ids[1]
    press(manager, Action.LEFT)
    assert scene.cursor_id == ids[0]
    press(manager, Action.LEFT)
    assert scene.cursor_id == ids[-1]
    press(manager, Action.RIGHT)
    assert scene.cursor_id == ids[0]


def test_cursor_order_is_row_major():
    manager, scene = build()
    visited = []
    for _ in range(7):
        visited.append(scene.cursor_id)
        press(manager, Action.RIGHT)
    assert visited == ["x0y0", "x1y0", "x2y0", "x3y0", "x4y0", "x5y0", "x0y1"]


def test_cursor_never_lands_on_destroyed_sector_over_full_cycle():
    destroyed = ("x1y0", "x3y0", "x5y4", "x0y2")
    manager, scene = build(destroyed=destroyed)
    for step in (Action.RIGHT, Action.LEFT):
        for _ in range(40):
            press(manager, step)
            assert scene.cursor_id not in destroyed


def test_cursor_visits_every_selectable_sector_once_per_cycle():
    destroyed = ("x1y0", "x3y0", "x5y4")
    manager, scene = build(destroyed=destroyed)
    seen = [scene.cursor_id]
    for _ in range(len(all_ids()) - len(destroyed) - 1):
        press(manager, Action.RIGHT)
        seen.append(scene.cursor_id)
    assert len(set(seen)) == len(all_ids()) - len(destroyed)
    press(manager, Action.RIGHT)
    assert scene.cursor_id == seen[0]


def test_single_remaining_sector_keeps_cursor():
    keep = "x4y3"
    manager, scene = build(destroyed=[sid for sid in all_ids() if sid != keep])
    assert scene.cursor_id == keep
    for step in (Action.RIGHT, Action.LEFT, Action.RIGHT):
        press(manager, step)
        assert scene.cursor_id == keep


def test_held_axis_does_not_move_cursor():
    manager, scene = build()
    for axis in (1, -1):
        for _ in range(100):
            press(manager, axis=axis)
            scene.update(STEP)
    assert scene.cursor_id == "x0y0"
    assert scene.phase == "select"


def test_confirm_sets_target_and_enters_aim_x():
    manager, scene = build(window_cells=2.0)
    press(manager, Action.RIGHT)
    press(manager, Action.CONFIRM)
    snap = scene.snapshot()
    assert snap["phase"] == "aim_x"
    assert snap["target_id"] == "x1y0"
    polygon = regions_for(scene.state.tactical_map)["x1y0"].polygon
    xs, ys = [x for x, _ in polygon], [y for _, y in polygon]
    assert snap["slider"]["window_x"] == pytest.approx([min(xs) - 0.5, max(xs) + 0.5])
    assert snap["slider"]["window_y"] == pytest.approx([0.0, max(ys) + 0.5])  # top edge clamps
    assert snap["aim"]["mark"] is not None and snap["aim"]["accuracy"] is None


def test_cursor_key_in_same_tick_as_confirm_uses_new_cursor():
    manager, scene = build()
    press(manager, Action.RIGHT, Action.CONFIRM)
    assert scene.target_id == "x1y0"


def test_aim_x_moves_only_x():
    manager, scene = build()
    press(manager, Action.CONFIRM)
    sweep(scene, scene.config.aiming.sweep_time)
    slider = scene.snapshot()["slider"]
    assert slider["x"] == pytest.approx(1.0)
    assert slider["y"] == 0.0
    assert slider["active"] == "x"


def test_select_phase_does_not_move_sliders():
    _, scene = build()
    sweep(scene, 5.0)
    slider = scene.snapshot()["slider"]
    assert (slider["x"], slider["y"], slider["active"]) == (0.0, 0.0, None)


def test_confirm_freezes_x_and_enters_aim_y():
    manager, scene = build()
    press(manager, Action.CONFIRM)
    sweep(scene, scene.config.aiming.sweep_time / 2)
    frozen = scene.snapshot()["slider"]["x"]
    press(manager, Action.CONFIRM)
    assert scene.phase == "aim_y"
    sweep(scene, 0.4)
    slider = scene.snapshot()["slider"]
    assert slider["x"] == frozen
    assert slider["y"] > 0.0
    assert slider["active"] == "y"


def test_confirm_in_aim_y_reports_in_same_tick():
    manager, scene = build(window_cells=2.0)
    press(manager, Action.RIGHT, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    snap = scene.snapshot()
    assert snap["phase"] == "report"
    assert snap["report"]["target_id"] == "x1y0"
    assert snap["report"]["impact_id"] == "x0y0"
    assert snap["slider"]["active"] is None


def test_impact_cell_follows_frozen_sliders():
    manager, scene = build(window_cells=2.0)
    for _ in range(14):
        press(manager, Action.RIGHT)
    assert scene.cursor_id == "x2y2"
    press(manager, Action.CONFIRM)
    sweep(scene, scene.config.aiming.sweep_time)
    press(manager, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    assert scene.snapshot()["report"]["impact_id"] == "x3y1"


def test_each_confirm_changes_exactly_one_phase():
    manager, scene = build()
    phases = [scene.phase]
    for _ in range(3):
        press(manager, Action.CONFIRM)
        phases.append(scene.phase)
    assert phases == ["select", "aim_x", "aim_y", "report"]


def test_one_space_press_through_session_advances_one_phase():
    session = GameSession(seed=1)
    session.scenes.switch("strike", run_result=dict(RUN_RESULT))
    for expected in ("aim_x", "aim_y", "report"):
        session.input.key_down("Space")
        for _ in range(6):
            session.advance(STEP)
        session.input.key_up("Space")
        assert session.scenes.snapshot()["phase"] == expected
    tap_space(session)
    assert session.scenes.current.name == "hub"
    session.advance(STEP)
    assert session.scenes.current.name == "hub"


@pytest.mark.parametrize("action", [Action.PAUSE, Action.MOD, Action.TELEMETRY])
def test_pause_mod_telemetry_are_ignored_in_every_phase(action):
    manager, scene = build()
    for _ in range(3):
        before = json.dumps(scene.snapshot())
        press(manager, action)
        assert json.dumps(scene.snapshot()) == before
        press(manager, Action.CONFIRM)
    press(manager, action)
    assert manager.current is scene
    assert scene.phase == "report"


def test_snapshot_is_complete_and_serializable_in_every_phase():
    manager, scene = build()
    for _ in range(4):
        snap = scene.snapshot()
        json.dumps(snap)
        assert snap["grid"] == {"cols": 6, "rows": 5}
        assert "command_center" in snap["labels"]
        assert all(isinstance(text, str) and text for text in snap["labels"].values())
        assert all("destroyed" in sector for sector in snap["campaign"]["sectors"])
        assert snap["captions"]
        assert all(isinstance(text, str) and text for text in snap["captions"].values())
        assert snap["hint"] == texts.HINTS[snap["phase"]]
        assert snap["projectile"] == {
            "tier": 2,
            "power": 300.0,
            "direct_damage": 300.0,
            "splash_pool": 150.0,
        }
        assert snap["run_result"] == RUN_RESULT
        if scene.phase != "report":
            press(manager, Action.CONFIRM)


def test_snapshot_cursor_only_in_select():
    manager, scene = build()
    assert scene.snapshot()["cursor_id"] == "x0y0"
    press(manager, Action.CONFIRM)
    assert scene.snapshot()["cursor_id"] is None


def test_snapshot_report_is_none_before_report():
    _, scene = build()
    assert scene.snapshot()["report"] is None


def test_snapshot_campaign_matches_state():
    _, scene = build()
    assert scene.snapshot()["campaign"] == scene.state.to_dict()


def test_session_fall_to_gate_enters_strike_with_run_result():
    session = GameSession(seed=1)
    fall = start_fall(session)
    fly_to_gate(session, fall)
    snap = session.scenes.snapshot()
    assert snap["scene"] == "strike"
    assert snap["phase"] == "select"
    assert set(snap["run_result"]) == set(RUN_RESULT_KEYS)
    assert snap["projectile"]["tier"] == snap["run_result"]["tier"]
    assert snap["projectile"]["power"] == snap["run_result"]["power"]


@pytest.mark.parametrize("key", RUN_RESULT_KEYS)
def test_missing_run_result_key_is_named(key):
    run_result = dict(RUN_RESULT)
    del run_result[key]
    with pytest.raises(RunResultError, match=key):
        StrikeScene().on_enter(run_result=run_result)


def test_missing_run_result_is_rejected():
    with pytest.raises(RunResultError, match="run_result"):
        StrikeScene().on_enter()


def test_non_dict_run_result_is_rejected():
    with pytest.raises(RunResultError, match="run_result"):
        StrikeScene().on_enter(run_result=[1, 2])


def test_failed_entry_keeps_previous_state():
    manager, scene = build()
    press(manager, Action.CONFIRM)
    with pytest.raises(RunResultError):
        scene.on_enter(run_result={"tier": 1})
    assert scene.phase == "aim_x"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("power", "600"),
        ("tier", None),
        ("power", float("nan")),
        ("power", float("inf")),
        ("power", -1),
        ("tier", -1),
        ("stars", True),
        ("mode", 5),
    ],
)
def test_invalid_run_result_value_is_rejected_naming_key(key, value):
    run_result = dict(RUN_RESULT, **{key: value})
    with pytest.raises(RunResultError, match=key):
        StrikeScene().on_enter(run_result=run_result)


def test_shipped_run_result_example_is_accepted():
    shipped = {
        "tier": 2,
        "xp": 300,
        "stars": 3,
        "depth": 900,
        "power": 600,
        "lives_left": 3,
        "mode": "normal",
    }
    scene = StrikeScene()
    scene.on_enter(run_result=shipped)
    assert scene.snapshot()["run_result"] == shipped


def test_zero_power_run_result_is_accepted():
    scene = StrikeScene()
    scene.on_enter(run_result=dict(RUN_RESULT, power=0))
    assert scene.snapshot()["run_result"]["power"] == 0


def test_reentry_resets_the_scene():
    manager, scene = build()
    for _ in range(3):
        press(manager, Action.CONFIRM)
    manager.switch("strike", run_result=dict(RUN_RESULT))
    snap = scene.snapshot()
    assert snap["phase"] == "select"
    assert snap["target_id"] is None
    assert snap["slider"]["x"] == 0.0


def test_stub_is_gone_and_session_switches_between_scenes():
    assert importlib.util.find_spec("src.core.stubs") is None
    session = GameSession(seed=1)
    for name in ("menu", "hub", "fall"):
        assert session.scenes.switch(name).name == name
    assert session.scenes.switch("strike", run_result=dict(RUN_RESULT)).name == "strike"
    assert session.scenes.switch("menu").name == "menu"


def test_session_shares_state_between_hub_and_strike():
    session = GameSession(seed=1)
    session.scenes.switch("hub")
    hub = session.scenes.current
    strike = session.scenes.switch("strike", run_result=dict(RUN_RESULT))
    assert strike.state is hub.state


def test_all_sectors_destroyed_enters_report_without_hit():
    manager, scene = build(destroyed=all_ids())
    snap = scene.snapshot()
    assert snap["phase"] == "report"
    assert snap["cursor_id"] is None
    report = snap["report"]
    assert (report["target_id"], report["impact_id"]) == (None, None)
    assert (report["chance"], report["intercepted"]) == (None, None)
    assert (report["hits"], report["destroyed"], report["traits"]) == ([], [], [])
    assert report["destruction_before"] == report["destruction_after"] == 100.0
    assert scene.state.stats.strikes == 0
    assert scene.state.stats.max_depth == 0.0
    assert scene.state.stats.total_stars == 0
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"


def test_strike_updates_stats_once():
    manager, scene = build()
    for _ in range(3):
        press(manager, Action.CONFIRM)
    stats = scene.state.stats
    assert (stats.strikes, stats.max_depth, stats.total_stars) == (1, 900.0, 3)
    press(manager, Action.RIGHT)
    press(manager, Action.LEFT)
    assert scene.state.stats.strikes == 1
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"
    assert scene.state.stats.strikes == 1


def test_stats_accumulate_over_strikes_and_keep_max_depth():
    state = StrikeScene().state
    manager, _ = build(state=state)
    for depth, stars in ((900.0, 3), (700.0, 2)):
        manager.switch("strike", run_result=dict(RUN_RESULT, depth=depth, stars=stars))
        for _ in range(4):
            press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"
    stats = state.stats
    assert (stats.strikes, stats.max_depth, stats.total_stars) == (2, 900.0, 5)


def test_injected_state_is_used():
    state = StrikeScene().state
    assert isinstance(state, CampaignState)
    _, scene = build(state=state)
    assert scene.state is state


def forecast_of(scene):
    tier = scene.run_result.tier
    tactical_map = scene.state.tactical_map
    return {
        sector.id: interception.chance(tactical_map, scene.config, sector, tier)
        for sector in tactical_map.sectors
        if not sector.destroyed
    }


def test_forecast_has_one_exact_entry_per_non_destroyed_sector():
    _, scene = build(destroyed=("x1y0", "x3y2"))
    forecast = scene.snapshot()["forecast"]
    assert set(forecast) == set(all_ids()) - {"x1y0", "x3y2"}
    assert forecast == forecast_of(scene)
    json.dumps(forecast)


def test_forecast_follows_projectile_tier():
    low, scene_low = build(run_result=dict(RUN_RESULT, tier=0))
    high, scene_high = build(run_result=dict(RUN_RESULT, tier=4))
    assert scene_low.snapshot()["forecast"]["x2y0"] > scene_high.snapshot()["forecast"]["x2y0"]


def test_forecast_is_empty_before_entry():
    assert StrikeScene().snapshot()["forecast"] == {}


def test_forecast_equals_report_chance_for_target():
    manager, scene = build()
    press(manager, Action.RIGHT)
    press(manager, Action.RIGHT)
    press(manager, Action.CONFIRM)
    assert scene.target_id == "x2y0"
    forecast = scene.snapshot()["forecast"]["x2y0"]
    press(manager, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    assert scene.snapshot()["report"]["chance"] == forecast


def play_strike(scene, manager, steps=2):
    for _ in range(steps):
        press(manager, Action.RIGHT)
    for _ in range(3):
        press(manager, Action.CONFIRM)
    return scene.snapshot()["report"]


class FixedRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


def test_roll_below_chance_is_intercepted():
    manager, scene = build(rng=FixedRng(0.0))
    report = play_strike(scene, manager)
    assert report["chance"] > 0.0
    assert report["intercepted"] is True


def test_roll_above_chance_is_not_intercepted():
    manager, scene = build(rng=FixedRng(0.999))
    report = play_strike(scene, manager)
    assert report["intercepted"] is False


def test_roll_equal_to_chance_is_not_intercepted_in_scene():
    manager, scene = build()
    chance = scene.snapshot()["forecast"]["x2y0"]
    scene.rng = FixedRng(chance)
    report = play_strike(scene, manager)
    assert report["chance"] == chance
    assert report["intercepted"] is False


def run_sequence(seed, rounds=12):
    manager, scene = build(rng=random.Random(seed))
    outcomes = []
    for _ in range(rounds):
        manager.switch("strike", run_result=dict(RUN_RESULT))
        outcomes.append(play_strike(scene, manager)["intercepted"])
    return outcomes


def test_same_seed_gives_same_interception_outcomes():
    assert run_sequence(1234) == run_sequence(1234)


def test_outcomes_are_booleans_drawn_from_the_injected_rng():
    outcomes = run_sequence(99)
    assert all(isinstance(value, bool) for value in outcomes)


def test_intercepted_strike_still_updates_stats():
    manager, scene = build(rng=FixedRng(0.0))
    report = play_strike(scene, manager)
    assert report["intercepted"] is True
    stats = scene.state.stats
    assert (stats.strikes, stats.max_depth, stats.total_stars) == (1, 900.0, 3)


def test_session_injects_interception_rng_derived_from_seed():
    def strike_rng(seed):
        session = GameSession(seed=seed)
        return session.scenes.switch("strike", run_result=dict(RUN_RESULT)).rng

    first, second = strike_rng(5), strike_rng(5)
    assert isinstance(first, random.Random)
    assert first.getstate() == second.getstate()


def test_session_interception_rng_is_separate_from_hub_rng():
    session = GameSession(seed=5)
    hub = session.scenes.switch("hub")
    strike = session.scenes.switch("strike", run_result=dict(RUN_RESULT))
    assert strike.rng is not hub.rng
    assert strike.rng.getstate() != hub.rng.getstate()


def finish_strike(manager, scene, steps=0, sweep_x=0.0):
    for _ in range(steps):
        press(manager, Action.RIGHT)
    press(manager, Action.CONFIRM)
    sweep(scene, sweep_x)
    press(manager, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    return scene.snapshot()["report"]


def test_projectile_exposes_direct_damage_and_splash_pool():
    _, scene = build(run_result=dict(RUN_RESULT, power=600.0))
    damage = scene.config.damage
    projectile = scene.snapshot()["projectile"]
    assert projectile["direct_damage"] == 600.0 * damage.damage_per_power
    assert projectile["splash_pool"] == projectile["direct_damage"] * damage.splash_ratio


def test_report_is_the_structured_strike_report():
    manager, scene = build(rng=FixedRng(0.999))
    report = finish_strike(manager, scene, steps=2)
    assert set(report) == {
        "target_id",
        "impact_id",
        "chance",
        "intercepted",
        "direct_damage",
        "hits",
        "destroyed",
        "traits",
        "destruction_before",
        "destruction_after",
        "lines",
        "flight",
    }
    assert report["intercepted"] is False
    expected = 300.0 * scene.config.damage.damage_per_power * scene.accuracy
    assert report["direct_damage"] == pytest.approx(expected)
    json.dumps(report)


def test_confirm_in_report_returns_to_hub_with_updated_values():
    manager, scene = build(rng=FixedRng(0.999), window_cells=2.0)
    report = finish_strike(manager, scene, steps=2)
    tactical_map = scene.state.tactical_map
    impact = tactical_map.sector(report["impact_id"])
    assert impact.hp == impact.max_hp - report["direct_damage"] or impact.destroyed
    assert report["hits"][0]["id"] == report["impact_id"]
    assert scene.state.destruction == report["destruction_after"]
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"
    hub_campaign = scene.state.to_dict()
    assert hub_campaign["destruction"] == report["destruction_after"]
    hp_by_id = {sector["id"]: sector["hp"] for sector in hub_campaign["sectors"]}
    assert hp_by_id[report["impact_id"]] == report["hits"][0]["hp_after"]


def test_intercepted_strike_leaves_campaign_unchanged():
    manager, scene = build(rng=FixedRng(0.0))
    before = scene.state.to_dict()
    report = finish_strike(manager, scene, steps=2)
    after = scene.state.to_dict()
    assert report["intercepted"] is True
    assert report["hits"] == [] and report["destroyed"] == []
    assert after["sectors"] == before["sectors"]
    assert after["destruction"] == before["destruction"]
    assert after["stats"]["strikes"] == 1


def test_destroying_strike_marks_cell_and_cursor_skips_it():
    manager, scene = build(
        rng=FixedRng(0.999), run_result=dict(RUN_RESULT, power=100000.0), window_cells=0.001
    )
    report = finish_strike(manager, scene, steps=0, sweep_x=0.0)
    assert report["destroyed"][0] == report["impact_id"]
    assert scene.state.destruction == report["destruction_after"] > 0.0
    press(manager, Action.CONFIRM)
    manager.switch("strike", run_result=dict(RUN_RESULT))
    snap = scene.snapshot()
    destroyed = set(report["destroyed"])
    assert snap["cursor_id"] not in destroyed
    assert not destroyed & set(snap["forecast"])
    assert all(
        sector["destroyed"] for sector in snap["campaign"]["sectors"] if sector["id"] in destroyed
    )


def test_report_snapshot_has_fields_and_ukrainian_lines():
    manager, scene = build(
        rng=FixedRng(0.999), run_result=dict(RUN_RESULT, power=100000.0), window_cells=0.001
    )
    report = finish_strike(manager, scene, steps=0)
    assert {"impact_id", "destroyed", "destruction_after", "lines"} <= set(report)
    assert report["lines"]
    assert scene.config.types[scene.state.tactical_map.sector(report["impact_id"]).type].label in (
        report["lines"][1]
    )
    json.dumps(report)


def test_report_lines_state_interception_when_intercepted():
    manager, scene = build(rng=FixedRng(0.0))
    report = finish_strike(manager, scene, steps=2)
    percent = round(report["chance"] * 100)
    assert texts.REPORT_INTERCEPTED.format(chance=percent) in report["lines"]
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"


def test_report_lines_absent_outside_report_phase():
    _, scene = build()
    assert scene.snapshot()["report"] is None
