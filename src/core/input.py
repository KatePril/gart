from enum import StrEnum


class Action(StrEnum):
    LEFT = "left"
    RIGHT = "right"
    UP = "up"
    DOWN = "down"
    PAUSE = "pause"
    MOD = "mod"
    TELEMETRY = "telemetry"
    CONFIRM = "confirm"


KEY_BINDINGS: dict[str, Action] = {
    "KeyA": Action.LEFT,
    "ArrowLeft": Action.LEFT,
    "KeyD": Action.RIGHT,
    "ArrowRight": Action.RIGHT,
    "KeyW": Action.UP,
    "ArrowUp": Action.UP,
    "KeyS": Action.DOWN,
    "ArrowDown": Action.DOWN,
    "Escape": Action.PAUSE,
    "KeyE": Action.MOD,
    "Tab": Action.TELEMETRY,
    "Space": Action.CONFIRM,
}


class InputState:
    def __init__(self) -> None:
        self._held_keys: set[str] = set()
        self._pressed: set[Action] = set()

    def key_down(self, code: str) -> None:
        action = KEY_BINDINGS.get(code)
        if action is None or code in self._held_keys:
            return  # unknown key or key auto-repeat
        self._held_keys.add(code)
        self._pressed.add(action)

    def press(self, action: Action) -> None:
        """A one-off action that comes from the mouse rather than from a key."""
        self._pressed.add(action)

    def key_up(self, code: str) -> None:
        self._held_keys.discard(code)

    def release_all(self) -> None:
        self._held_keys.clear()

    def is_held(self, action: Action) -> bool:
        return any(KEY_BINDINGS[code] == action for code in self._held_keys)

    @property
    def axis(self) -> int:
        return int(self.is_held(Action.RIGHT)) - int(self.is_held(Action.LEFT))

    def consume_pressed(self) -> set[Action]:
        pressed, self._pressed = self._pressed, set()
        return pressed
