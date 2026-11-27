from src.core.session import GameSession
from src.menu import texts

STEP = 1 / 60


def tap(session, code):
    session.input.key_down(code)
    snapshot = session.advance(STEP)
    session.input.key_up(code)
    return snapshot


def in_fall():
    session = GameSession(seed=1)
    session.scenes.switch("fall")
    session.advance(STEP)
    return session


def test_no_pause_outside_the_fall():
    session = GameSession(seed=1)
    snapshot = tap(session, "Escape")
    assert snapshot["scene"] == "menu"
    assert snapshot["pause"] is None


def test_escape_freezes_the_fall():
    session = in_fall()
    snapshot = tap(session, "Escape")
    assert snapshot["pause"] == {"title": texts.PAUSE_TITLE, "hint": texts.PAUSE_HINT}
    depth = snapshot["depth"]
    for _ in range(30):
        snapshot = session.advance(STEP)
    assert snapshot["depth"] == depth


def test_second_escape_resumes():
    session = in_fall()
    tap(session, "Escape")
    snapshot = tap(session, "Escape")
    assert snapshot["pause"] is None
    depth = snapshot["depth"]
    assert session.advance(STEP)["depth"] > depth


def test_steering_is_ignored_while_paused():
    session = in_fall()
    tap(session, "Escape")
    session.input.key_down("KeyD")
    x = session.advance(STEP)["x"]
    for _ in range(30):
        assert session.advance(STEP)["x"] == x


def test_space_while_paused_leaves_to_the_hub():
    session = in_fall()
    tap(session, "Escape")
    snapshot = tap(session, "Space")
    assert snapshot["scene"] == "hub"
    assert snapshot["pause"] is None


def test_pause_is_dropped_when_the_scene_changes():
    session = in_fall()
    tap(session, "Escape")
    session.scenes.switch("hub")
    assert session.advance(STEP)["pause"] is None
    assert session.pause.paused is False
