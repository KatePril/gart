import math
from dataclasses import dataclass
from typing import Any


@dataclass
class PhysicsConfig:
    base_speed: float = 8.0
    sqrt_coef: float = 1.4
    shaft_width: float = 24.0
    lateral_accel: float = 110.0
    lateral_max_speed: float = 22.0
    lateral_drag: float = 6.0
    start_x: float = 0.0
    checkpoint_interval: float = 1000.0
    respawn_invulnerability: float = 1.0
    death_delay: float = 0.8

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PhysicsConfig":
        fields = cls.__dataclass_fields__
        return cls(**{key: value for key, value in data.items() if key in fields})


def fall_speed(depth: float, config: PhysicsConfig) -> float:
    return config.base_speed + config.sqrt_coef * math.sqrt(max(depth, 0.0))


@dataclass
class FallBody:
    config: PhysicsConfig
    depth: float = 0.0
    x: float = 0.0
    vx: float = 0.0
    speed_factor: float = 1.0  # < 1 while slowed down (net obstacle)
    slow_timer: float = 0.0

    def __post_init__(self) -> None:
        self.x = self.config.start_x

    def apply_slow(self, factor: float, duration: float) -> None:
        self.speed_factor = factor
        self.slow_timer = max(self.slow_timer, duration)

    @property
    def speed(self) -> float:
        return fall_speed(self.depth, self.config) * self.speed_factor

    def step(self, dt: float, axis: int) -> None:
        cfg = self.config
        self.depth += self.speed * dt

        if self.slow_timer > 0:
            self.slow_timer -= dt
            if self.slow_timer <= 0:
                self.slow_timer = 0.0
                self.speed_factor = 1.0

        # Lateral thrust with inertia: input accelerates, no input applies drag.
        if axis:
            self.vx += axis * cfg.lateral_accel * dt
        else:
            self.vx -= self.vx * min(cfg.lateral_drag * dt, 1.0)
        self.vx = max(-cfg.lateral_max_speed, min(cfg.lateral_max_speed, self.vx))
        self.x += self.vx * dt

        half = cfg.shaft_width / 2
        if abs(self.x) > half:
            self.x = math.copysign(half, self.x)
            self.vx = 0.0
