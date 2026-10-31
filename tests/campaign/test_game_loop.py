from src.core.session import GameSession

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
