from typing import Any

from src.core.input import Action


class Scene:
    name = "scene"

    def __init__(self) -> None:
        self.manager: SceneManager | None = None

    def on_enter(self, **params: Any) -> None:
        pass

    def on_exit(self) -> None:
        pass

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        pass

    def update(self, dt: float) -> None:
        pass

    def snapshot(self) -> dict[str, Any]:
        return {}


class SceneManager:
    def __init__(self) -> None:
        self._scenes: dict[str, Scene] = {}
        self.current: Scene | None = None

    def register(self, scene: Scene) -> None:
        scene.manager = self
        self._scenes[scene.name] = scene

    def has(self, name: str) -> bool:
        return name in self._scenes

    def switch(self, name: str, **params: Any) -> Scene:
        if name not in self._scenes:
            raise KeyError(f"Unknown scene: {name}")
        if self.current is not None:
            self.current.on_exit()
        self.current = self._scenes[name]
        self.current.on_enter(**params)
        return self.current

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        if self.current is not None:
            self.current.handle_input(pressed, axis)

    def update(self, dt: float) -> None:
        if self.current is not None:
            self.current.update(dt)

    def snapshot(self) -> dict[str, Any]:
        if self.current is None:
            return {"scene": None}
        return {"scene": self.current.name, **self.current.snapshot()}
