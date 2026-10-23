import math
from dataclasses import dataclass
from typing import Any


@dataclass
class CameraConfig:
    pixels_per_meter: float = 22.0
    smoothing: float = 6.0
    look_ahead: float = 6.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CameraConfig":
        fields = cls.__dataclass_fields__
        return cls(**{key: value for key, value in data.items() if key in fields})


class Camera:

    def __init__(self, config: CameraConfig) -> None:
        self.config = config
        self.y = 0.0  # depth in meters at the screen's focus line

    def snap(self, depth: float) -> None:
        self.y = depth + self.config.look_ahead

    def update(self, dt: float, depth: float) -> None:
        target = depth + self.config.look_ahead
        # Frame-rate independent exponential smoothing.
        self.y += (target - self.y) * (1 - math.exp(-self.config.smoothing * dt))
