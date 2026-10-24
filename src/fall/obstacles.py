from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from src.fall.shaft import PlacedSection


@dataclass(frozen=True)
class ObstacleConfig:
    body_radius: float = 0.55
    net_slow_factor: float = 0.7
    net_slow_duration: float = 2.0
    lethal: tuple[str, ...] = ("slab", "beam")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ObstacleConfig":
        net = data.get("net", {})
        return cls(
            body_radius=data.get("body_radius", cls.body_radius),
            net_slow_factor=net.get("slow_factor", cls.net_slow_factor),
            net_slow_duration=net.get("slow_duration", cls.net_slow_duration),
            lethal=tuple(
                kind
                for kind, props in data.items()
                if isinstance(props, dict) and props.get("lethal")
            ),
        )


@dataclass(frozen=True)
class Obstacle:
    kind: str
    x: float  # center (for a beam: the starting center)
    top: float
    w: float
    h: float
    x_max: float | None = None  # beam only: far end of the sweep
    speed: float = 0.0

    @property
    def bottom(self) -> float:
        return self.top + self.h

    def center_x(self, t: float) -> float:
        if self.x_max is None or self.speed <= 0 or self.x_max == self.x:
            return self.x
        span = abs(self.x_max - self.x)
        travelled = (self.speed * t) % (2 * span)
        if travelled > span:
            travelled = 2 * span - travelled
        return self.x + travelled * (1 if self.x_max > self.x else -1)

    def hits_circle(self, cx: float, cy: float, radius: float, t: float) -> bool:
        center = self.center_x(t)
        nearest_x = max(center - self.w / 2, min(cx, center + self.w / 2))
        nearest_y = max(self.top, min(cy, self.bottom))
        return (cx - nearest_x) ** 2 + (cy - nearest_y) ** 2 <= radius**2

    def to_dict(self, t: float) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "x": self.center_x(t),
            "y": self.top,
            "w": self.w,
            "h": self.h,
        }


def build_obstacles(placed: PlacedSection) -> list[Obstacle]:
    result = []
    for item in placed.section.obstacles:
        result.append(
            Obstacle(
                kind=item["type"],
                x=item.get("x_min", item["x"]),
                top=placed.top + item["y"],
                w=item["w"],
                h=item["h"],
                x_max=item.get("x_max"),
                speed=item.get("speed", 0.0),
            )
        )
    return result


class ObstacleField:
    def __init__(self, config: ObstacleConfig) -> None:
        self.config = config
        self._obstacles: list[Obstacle] = []  # ordered by top
        self._tops: list[float] = []
        self._synced = 0
        self._max_height = 0.0

    def sync(
        self,
        placed: list[PlacedSection],
        blocked: Sequence[tuple[float, float]] = (),
    ) -> None:
        for section in placed[self._synced :]:
            for obstacle in sorted(build_obstacles(section), key=lambda o: o.top):
                if any(obstacle.top < b and obstacle.bottom > a for a, b in blocked):
                    continue
                self._obstacles.append(obstacle)
                self._tops.append(obstacle.top)
                self._max_height = max(self._max_height, obstacle.h)
        self._synced = len(placed)

    def in_range(self, top: float, bottom: float) -> list[Obstacle]:
        start = bisect_right(self._tops, top - self._max_height)
        end = bisect_right(self._tops, bottom)
        return [o for o in self._obstacles[start:end] if o.bottom >= top]

    def collisions(self, x: float, depth: float, t: float) -> list[Obstacle]:
        radius = self.config.body_radius
        return [
            obstacle
            for obstacle in self.in_range(depth - radius, depth + radius)
            if obstacle.hits_circle(x, depth, radius, t)
        ]
