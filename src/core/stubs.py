from typing import Any

from src.core.input import Action
from src.core.scenes import Scene


class MenuScene(Scene):
    name = "menu"

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        if Action.CONFIRM in pressed and self.manager is not None:
            self.manager.switch("hub")

    def snapshot(self) -> dict[str, Any]:
        return {"title": "Gart", "hint": "Space - start"}

