import json

import pytest

from src.core.config import CANVAS_HEIGHT, CANVAS_WIDTH
from src.core.input import Action
from src.core.session import DEV_RUN_RESULT_ENV, GameSession
from src.fall.scene import FallScene

STEP = 1 / 60
DEV_RUN_RESULT = {
    "tier": 2,
    "xp": 300,
    "stars": 3,
    "depth": 900,
    "power": 600,
    "lives_left": 3,
    "mode": "normal",
}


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


def test_space_in_menu_opens_hub():
    session = GameSession()
    session.handle_message({"type": "key_down", "code": "Space"})
    assert session.advance(STEP)["scene"] == "hub"


def test_menu_hint_pressed_once_does_not_skip_scenes():
    session = GameSession()
    session.handle_message({"type": "key_down", "code": "Space"})
    session.advance(STEP)
    assert Action.CONFIRM not in session.input.consume_pressed()
    assert session.scenes.current.name == "hub"


def press_space(session: GameSession) -> dict:
    session.handle_message({"type": "key_down", "code": "Space"})
    snapshot = session.advance(STEP)
    session.handle_message({"type": "key_up", "code": "Space"})
    return snapshot


@pytest.mark.parametrize("value", [None, "", "   "])
def test_shortcut_off_hub_launch_starts_real_fall(monkeypatch, value):
    if value is None:
        monkeypatch.delenv(DEV_RUN_RESULT_ENV, raising=False)
    else:
        monkeypatch.setenv(DEV_RUN_RESULT_ENV, value)
    session = GameSession(seed=1)
    press_space(session)
    snapshot = press_space(session)
    assert snapshot["scene"] == "fall"
    assert isinstance(session.scenes.current, FallScene)


def test_shortcut_from_env_enters_strike_after_hub_launch(monkeypatch):
    monkeypatch.setenv(DEV_RUN_RESULT_ENV, json.dumps(DEV_RUN_RESULT))
    session = GameSession(seed=1)
    press_space(session)
    assert session.scenes.current.name == "hub"
    snapshot = press_space(session)
    assert snapshot["scene"] == "strike"
    assert snapshot["phase"] == "select"
    assert snapshot["run_result"] == DEV_RUN_RESULT
    assert snapshot["campaign"]["stats"]["attempts"] == 1


def test_shortcut_parameter_enters_strike_after_hub_launch(monkeypatch):
    monkeypatch.delenv(DEV_RUN_RESULT_ENV, raising=False)
    session = GameSession(seed=1, dev_run_result=DEV_RUN_RESULT)
    press_space(session)
    snapshot = press_space(session)
    assert snapshot["scene"] == "strike"
    assert snapshot["run_result"] == DEV_RUN_RESULT
    assert snapshot["campaign"]["stats"]["attempts"] == 1


def test_shortcut_parameter_overrides_env(monkeypatch):
    monkeypatch.setenv(DEV_RUN_RESULT_ENV, json.dumps({**DEV_RUN_RESULT, "tier": 1}))
    session = GameSession(seed=1, dev_run_result=DEV_RUN_RESULT)
    press_space(session)
    assert press_space(session)["run_result"]["tier"] == 2


def test_shortcut_full_strike_returns_to_hub(monkeypatch):
    monkeypatch.delenv(DEV_RUN_RESULT_ENV, raising=False)
    session = GameSession(seed=1, dev_run_result=DEV_RUN_RESULT)
    press_space(session)
    press_space(session)
    for expected in ("aim_x", "aim_y", "report"):
        assert press_space(session)["phase"] == expected
    snapshot = press_space(session)
    assert snapshot["scene"] == "hub"
    assert snapshot["campaign"]["stats"]["attempts"] == 1
    assert snapshot["campaign"]["stats"]["strikes"] == 1


@pytest.mark.parametrize("value", ["{not json", "[1, 2]", "42"])
def test_shortcut_invalid_value_names_variable(monkeypatch, value):
    monkeypatch.setenv(DEV_RUN_RESULT_ENV, value)
    with pytest.raises(ValueError, match=DEV_RUN_RESULT_ENV):
        GameSession()


def test_shortcut_missing_key_fails_at_strike_intake(monkeypatch):
    monkeypatch.delenv(DEV_RUN_RESULT_ENV, raising=False)
    partial = {key: value for key, value in DEV_RUN_RESULT.items() if key != "power"}
    session = GameSession(seed=1, dev_run_result=partial)
    press_space(session)
    session.handle_message({"type": "key_down", "code": "Space"})
    with pytest.raises(ValueError, match="power"):
        session.advance(STEP)


def test_client_language_message_switches_the_language():
    from src.core import i18n

    session = GameSession(seed=1)
    session.handle_message({"type": "language", "code": "en"})
    snapshot = session.advance(0.0)
    assert (i18n.language(), snapshot["language"]) == ("en", "en")
    assert snapshot["client_texts"]["muted"] == "Sound off · M"


def test_unknown_language_message_is_ignored():
    from src.core import i18n

    session = GameSession(seed=1)
    session.handle_message({"type": "language", "code": "xx"})
    assert i18n.language() == i18n.DEFAULT_LANGUAGE
