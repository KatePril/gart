from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ModConfig:
    duration: float = 3.0  # seconds of invulnerability per activation
    cooldown: float = 30.0  # seconds from one activation to the next

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ModConfig":
        fields = cls.__dataclass_fields__
        return cls(**{key: value for key, value in data.items() if key in fields})


class InvulnerabilityMod:
    """The invulnerability mod: grants a short invulnerability, then recharges."""

    def __init__(self, config: ModConfig, unlocked: bool) -> None:
        self.config = config
        self.unlocked = unlocked
        self.cooldown_left = 0.0

    @property
    def ready(self) -> bool:
        return self.unlocked and self.cooldown_left <= 0

    def activate(self) -> float:
        """Returns the granted invulnerability in seconds, 0 when the mod is not ready."""
        if not self.ready:
            return 0.0
        self.cooldown_left = self.config.cooldown
        return self.config.duration

    def update(self, dt: float) -> None:
        self.cooldown_left = max(0.0, self.cooldown_left - dt)

    def snapshot(self) -> dict[str, Any]:
        return {"unlocked": self.unlocked, "ready": self.ready, "cooldown": self.cooldown_left}
