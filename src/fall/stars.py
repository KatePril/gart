from bisect import bisect_left, bisect_right
from dataclasses import dataclass

from src.fall.shaft import PlacedSection


@dataclass(frozen=True)
class Star:
    id: str
    x: float
    y: float  # depth


def build_stars(placed: PlacedSection) -> list[Star]:
    return [
        Star(f"{placed.top:g}:{index}", item["x"], placed.top + item["y"])
        for index, item in enumerate(placed.section.stars)
    ]


class StarField:

    def __init__(self) -> None:
        self._stars: list[Star] = []  # ordered by depth
        self._depths: list[float] = []
        self._synced = 0
        self.collected: set[str] = set()

    def sync(self, placed: list[PlacedSection]) -> None:
        for section in placed[self._synced :]:
            for star in sorted(build_stars(section), key=lambda s: s.y):
                self._stars.append(star)
                self._depths.append(star.y)
        self._synced = len(placed)

    def in_range(self, top: float, bottom: float) -> list[Star]:
        start = bisect_left(self._depths, top)
        end = bisect_right(self._depths, bottom)
        return [s for s in self._stars[start:end] if s.id not in self.collected]

    def collect(self, x: float, depth: float, radius: float) -> list[Star]:
        picked = [
            star
            for star in self.in_range(depth - radius, depth + radius)
            if (star.x - x) ** 2 + (star.y - depth) ** 2 <= radius**2
        ]
        self.collected.update(star.id for star in picked)
        return picked
