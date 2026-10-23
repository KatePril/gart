from typing import Any

from src.core.input import Action
from src.core.scenes import Scene


class MenuScene(Scene):
    name = "menu"

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        if Action.CONFIRM in pressed and self.manager is not None:
            self.manager.switch("fall")

    def snapshot(self) -> dict[str, Any]:
        return {"title": "Gart", "hint": "Space - start"}


class StrikeScene(Scene):
    name = "strike"

    def __init__(self) -> None:
        super().__init__()
        self.run_result: dict[str, Any] = {}

    def on_enter(self, **params: Any) -> None:
        self.run_result = params.get("run_result", {})

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        if Action.CONFIRM in pressed and self.manager is not None:
            self.manager.switch("menu")

    def snapshot(self) -> dict[str, Any]:
        return {"run_result": self.run_result, "hint": "Space - menu"}
