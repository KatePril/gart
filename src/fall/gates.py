import random
from bisect import bisect_right
from dataclasses import dataclass
from typing import Any

from src.core.configs import ConfigError


@dataclass(frozen=True)
class GateConfig:
    min_gap: float = 800.0
    max_gap: float = 1500.0
    width: float = 10.0
    height: float = 4.0
    clear_margin: float = 8.0  # obstacle-free band above and below a gate

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GateConfig":
        fields = cls.__dataclass_fields__
        config = cls(**{key: value for key, value in data.items() if key in fields})
        if not 0 < config.min_gap <= config.max_gap:
            raise ConfigError("gates.json: need 0 < min_gap <= max_gap")
        if config.width <= 0 or config.height <= 0:
            raise ConfigError("gates.json: width and height must be positive")
        return config


@dataclass(frozen=True)
class Gate:
    depth: float  # upper edge
    x: float
    width: float
    height: float

    def contains(self, x: float, depth: float) -> bool:
        half = self.width / 2
        return (
            self.x - half <= x <= self.x + half
            and self.depth <= depth <= self.depth + self.height
        )

    def to_dict(self) -> dict[str, float]:
        return {"x": self.x, "y": self.depth, "w": self.width, "h": self.height}


class GateTrack:
    def __init__(
        self,
        config: GateConfig,
        shaft_width: float,
        seed: int | None = None,
    ) -> None:
        self.config = config
        self.shaft_width = shaft_width
        self.gates: list[Gate] = []
        self._depths: list[float] = []
        self._rng = random.Random(seed)

    def passed(self, depth: float) -> Gate | None:
        """The deepest gate the body has fully flown past at `depth`."""
        index = bisect_right(self._depths, depth) - 1
        while index >= 0 and self.gates[index].depth + self.gates[index].height > depth:
            index -= 1
        return self.gates[index] if index >= 0 else None

    def ensure(self, depth: float) -> None:
        while not self.gates or self.gates[-1].depth < depth:
            self._append()

    def _append(self) -> None:
        cfg = self.config
        previous = self.gates[-1].depth if self.gates else 0.0
        gap = self._rng.uniform(cfg.min_gap, cfg.max_gap)
        reach = max(self.shaft_width / 2 - cfg.width / 2, 0.0)
        gate = Gate(previous + gap, self._rng.uniform(-reach, reach), cfg.width, cfg.height)
        self.gates.append(gate)
        self._depths.append(gate.depth)

    def bands(self) -> list[tuple[float, float]]:
        margin = self.config.clear_margin
        return [(g.depth - margin, g.depth + g.height + margin) for g in self.gates]

    def hit(self, x: float, depth: float) -> Gate | None:
        index = bisect_right(self._depths, depth) - 1
        if index >= 0 and self.gates[index].contains(x, depth):
            return self.gates[index]
        return None

    def in_range(self, top: float, bottom: float) -> list[Gate]:
        return [
            g for g in self.gates if g.depth + g.height >= top and g.depth <= bottom
        ]
