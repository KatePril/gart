import pytest

from src.core.input import Action
from src.core.scenes import Scene, SceneManager
from src.core.stubs import MenuScene, StrikeScene


class Probe(Scene):
    name = "probe"

    def __init__(self):
        super().__init__()
        self.log: list[str] = []

    def on_enter(self, **params):
        self.log.append(f"enter {params}")

    def on_exit(self):
        self.log.append("exit")

    def update(self, dt):
        self.log.append("update")


def test_switch_calls_hooks_in_order():
    manager = SceneManager()
    probe = Probe()
    manager.register(probe)
    manager.register(MenuScene())
    manager.switch("probe", a=1)
    manager.update(0.1)
    manager.switch("menu")
    assert probe.log == ["enter {'a': 1}", "update", "exit"]
    assert manager.current.name == "menu"


def test_unknown_scene():
    with pytest.raises(KeyError):
        SceneManager().switch("nope")


def test_empty_manager_is_safe():
    manager = SceneManager()
    manager.update(0.1)
    manager.handle_input({Action.CONFIRM}, 0)
    assert manager.snapshot() == {"scene": None}


def test_menu_confirm_starts_fall():
    manager = SceneManager()
    manager.register(MenuScene())
    fall = Probe()
    fall.name = "fall"
    manager.register(fall)
    manager.switch("menu")
    manager.handle_input({Action.CONFIRM}, 0)
    assert manager.current is fall


def test_strike_stub_shows_run_result_and_returns_to_menu():
    manager = SceneManager()
    manager.register(MenuScene())
    manager.register(StrikeScene())
    manager.switch("strike", run_result={"tier": 2})
    assert manager.snapshot()["run_result"] == {"tier": 2}
    manager.handle_input({Action.CONFIRM}, 0)
    assert manager.current.name == "menu"
