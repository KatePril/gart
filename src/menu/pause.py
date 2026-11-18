from typing import Any

from src.core.input import Action
from src.core.scenes import SceneManager
from src.menu import texts

PAUSABLE_SCENES = ("fall",)
EXIT_SCENE = "hub"


class PauseControl:
    """Esc toggles a pause over pausable scenes; Space while paused leaves to the hub."""

    def __init__(self, scenes: SceneManager) -> None:
        self.scenes = scenes
        self.paused = False

    def _pausable(self) -> bool:
        current = self.scenes.current
        if current is None or current.name not in PAUSABLE_SCENES:
            return False
        return getattr(current, "pause_allowed", True)

    def handle(self, pressed: set[Action]) -> bool:
        """Returns True when the pause takes this tick, so the scene must not run."""
        if not self._pausable():
            self.paused = False
            return False
        if Action.PAUSE in pressed:
            self.paused = not self.paused
            return True
        if self.paused and Action.CONFIRM in pressed:
            self.paused = False
            self.scenes.switch(EXIT_SCENE)
            return True  # the same Space must not also confirm in the hub
        return self.paused

    def snapshot(self) -> dict[str, Any] | None:
        if not self.paused:
            return None
        return {"title": texts.PAUSE_TITLE, "hint": texts.PAUSE_HINT}
