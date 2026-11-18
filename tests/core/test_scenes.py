import pytest

from src.core.input import Action
from src.core.scenes import Scene, SceneManager
from src.menu.scene import MenuScene
from src.strike.scene import StrikeScene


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


def test_menu_confirm_opens_hub():
    manager = SceneManager()
    manager.register(MenuScene())
    hub = Probe()
    hub.name = "hub"
    manager.register(hub)
    manager.switch("menu")
    manager.handle_input({Action.CONFIRM}, 0)
    assert manager.current is hub


def test_strike_shows_run_result_and_report_returns_to_hub():
    run_result = {
        "tier": 2,
        "xp": 150.0,
        "stars": 3,
        "depth": 900.0,
        "power": 300.0,
        "lives_left": 2,
        "mode": "normal",
    }
    manager = SceneManager()
    hub = Probe()
    hub.name = "hub"
    manager.register(hub)
    manager.register(StrikeScene())
    manager.switch("strike", run_result=run_result)
    assert manager.snapshot()["run_result"] == run_result
    for _ in range(4):
        assert manager.current.name == "strike"
        manager.handle_input({Action.CONFIRM}, 0)
    assert manager.current is hub
