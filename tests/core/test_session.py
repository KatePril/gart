from src.core.config import CANVAS_HEIGHT, CANVAS_WIDTH
from src.core.input import Action
from src.core.session import GameSession

STEP = 1 / 60


def test_canvas_size():
    assert (CANVAS_WIDTH, CANVAS_HEIGHT) == (1280, 720)


def test_session_starts_in_menu():
    assert GameSession().advance(0)["scene"] == "menu"


def test_key_messages_drive_input_state():
    session = GameSession()
    session.handle_message({"type": "key_down", "code": "KeyD"})
    assert session.input.axis == 1
    session.handle_message({"type": "key_up", "code": "KeyD"})
    assert session.input.axis == 0


def test_release_all_message():
    session = GameSession()
    session.handle_message({"type": "key_down", "code": "KeyA"})
    session.handle_message({"type": "release_all"})
    assert session.input.axis == 0


def test_unknown_message_is_ignored():
    session = GameSession()
    session.handle_message({"type": "nonsense"})
    session.handle_message({})
    assert session.input.consume_pressed() == set()


def test_space_in_menu_starts_fall():
    session = GameSession()
    session.handle_message({"type": "key_down", "code": "Space"})
    assert session.advance(STEP)["scene"] == "fall"


def test_menu_hint_pressed_once_does_not_skip_scenes():
    session = GameSession()
    session.handle_message({"type": "key_down", "code": "Space"})
    session.advance(STEP)
    assert Action.CONFIRM not in session.input.consume_pressed()
    assert session.scenes.current.name == "fall"
