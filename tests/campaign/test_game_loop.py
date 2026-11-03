import json

from src.core.session import GameSession
from tests.fall.test_run_flow import fly_to_gate

STEP = 1 / 60


def tap(session, code="Space"):
    session.handle_message({"type": "key_down", "code": code})
    session.advance(STEP)
    session.handle_message({"type": "key_up", "code": code})
    return session.advance(STEP)


def launch(seed):
    session = GameSession(seed=seed)
    tap(session)
    tap(session)
    return session


def test_session_goes_menu_to_hub_to_fall():
    session = GameSession(seed=5)
    assert session.advance(0)["scene"] == "menu"
    assert tap(session)["scene"] == "hub"
    assert tap(session)["scene"] == "fall"


def test_launch_records_one_attempt():
    session = launch(5)
    hub = session.scenes._scenes["hub"]
    assert hub.state.stats.attempts == 1


def test_hub_snapshot_starts_at_zero():
    session = GameSession(seed=5)
    snap = tap(session)
    assert snap["scene"] == "hub"
    assert snap["campaign"]["destruction"] == 0
    assert len(snap["campaign"]["sectors"]) == 30
    assert snap["campaign"]["stats"] == {
        "attempts": 0,
        "strikes": 0,
        "max_depth": 0.0,
        "total_stars": 0,
    }


def test_same_seed_gives_same_fall_seed():
    first = launch(42).scenes.current.seed
    second = launch(42).scenes.current.seed
    assert first is not None
    assert first == second


def test_different_seeds_give_different_fall_seeds():
    assert launch(1).scenes.current.seed != launch(2).scenes.current.seed


def test_single_menu_press_ends_in_hub_not_fall():
    session = GameSession(seed=5)
    session.handle_message({"type": "key_down", "code": "Space"})
    for _ in range(5):
        snap = session.advance(STEP)
    assert snap["scene"] == "hub"
    assert session.scenes.current.state.stats.attempts == 0


def record(session):
    log = []
    original = session.advance

    def advance(delta_time):
        snapshot = original(delta_time)
        log.append(json.dumps(snapshot, sort_keys=True))
        return snapshot

    session.advance = advance
    return log


def play_cycle(session, cursor_steps=0):
    fall_snapshot = tap(session)
    assert fall_snapshot["scene"] == "fall"
    assert fall_snapshot["tier"] == 0
    fall = session.scenes.current
    fly_to_gate(session, fall)
    session.handle_message({"type": "release_all"})
    strike = session.scenes.current
    assert strike.name == "strike"
    assert strike.phase == "select"
    for _ in range(cursor_steps):
        tap(session, "KeyD")
    assert tap(session)["phase"] == "aim_x"
    assert tap(session)["phase"] == "aim_y"
    report_snapshot = tap(session)
    assert report_snapshot["phase"] == "report"
    assert report_snapshot["report"] is not None
    assert tap(session)["scene"] == "hub"
    return strike.run_result, report_snapshot


def test_two_full_cycles_update_the_hub_counters():
    session = GameSession(seed=7)
    assert tap(session)["scene"] == "hub"
    hub = session.scenes.current
    assert hub.state.stats.strikes == 0

    first_result, first_report = play_cycle(session)
    stats = hub.state.stats
    assert stats.attempts == 1
    assert stats.strikes == 1
    assert stats.max_depth == first_result.depth
    assert stats.total_stars == first_result.stars
    first_destruction = hub.state.destruction
    assert first_destruction >= 0
    assert first_destruction == first_report["report"]["destruction_after"]


    second_result, _ = play_cycle(session, cursor_steps=1)
    assert stats.attempts == 2
    assert stats.strikes == 2
    assert stats.max_depth == max(first_result.depth, second_result.depth)
    assert stats.total_stars == first_result.stars + second_result.stars
    assert hub.state.destruction >= first_destruction
    assert session.scenes.snapshot()["campaign"]["stats"]["strikes"] == 2


def test_second_fall_starts_at_tier_zero():
    session = GameSession(seed=7)
    tap(session)
    play_cycle(session)
    snapshot = tap(session)
    assert snapshot["scene"] == "fall"
    assert snapshot["tier"] == 0
    assert snapshot["xp"] == 0


def run_scripted_session(seed):
    session = GameSession(seed=seed)
    log = record(session)
    tap(session)
    play_cycle(session)
    play_cycle(session, cursor_steps=1)
    return session, log


def test_same_seed_and_input_give_identical_snapshots_at_every_step():
    first_session, first_log = run_scripted_session(11)
    second_session, second_log = run_scripted_session(11)
    assert len(first_log) == len(second_log)
    assert len(first_log) > 100
    assert first_log == second_log
    assert first_session.scenes.snapshot() == second_session.scenes.snapshot()


def test_different_seeds_give_different_runs():
    _, first_log = run_scripted_session(11)
    _, second_log = run_scripted_session(12)
    assert first_log != second_log


def test_hub_and_strike_share_one_campaign_state():
    session = GameSession(seed=3)
    hub = session.scenes._scenes["hub"]
    strike = session.scenes._scenes["strike"]
    assert hub.state is strike.state
    tap(session)
    play_cycle(session)
    assert hub.state is strike.state
    assert hub.state.stats.strikes == 1
