import random
from dataclasses import dataclass, field
from typing import Any

from src.core.configs import ConfigError, ConfigLoader

LOOKAHEAD = 200.0  # meters of shaft kept generated below the player


@dataclass(frozen=True)
class Section:
    id: str
    length: float
    min_depth: float = 0.0
    start: bool = False
    obstacles: tuple[dict[str, Any], ...] = ()
    stars: tuple[dict[str, float], ...] = ()


@dataclass(frozen=True)
class PlacedSection:
    section: Section
    top: float  # depth where this section begins

    @property
    def bottom(self) -> float:
        return self.top + self.section.length


def parse_section(data: dict[str, Any], shaft_width: float) -> Section:
    try:
        section = Section(
            id=data["id"],
            length=float(data["length"]),
            min_depth=float(data.get("min_depth", 0.0)),
            start=bool(data.get("start", False)),
            obstacles=tuple(data.get("obstacles", [])),
            stars=tuple(data.get("stars", [])),
        )
    except KeyError as error:
        raise ConfigError(f"Section is missing field {error}") from None

    if section.length <= 0:
        raise ConfigError(f"Section {section.id}: length must be positive")
    half = shaft_width / 2
    for item in section.obstacles:
        left, right = item["x"] - item["w"] / 2, item["x"] + item["w"] / 2
        if item["y"] < 0 or item["y"] + item["h"] > section.length:
            raise ConfigError(f"Section {section.id}: obstacle leaves the section")
        if item["type"] != "beam" and (left < -half or right > half):
            raise ConfigError(f"Section {section.id}: obstacle leaves the shaft")
    for item in section.stars:
        if not 0 <= item["y"] <= section.length or abs(item["x"]) > half:
            raise ConfigError(f"Section {section.id}: star is outside the section")
    return section


def load_sections(configs: ConfigLoader, shaft_width: float) -> list[Section]:
    sections = [
        parse_section(data, shaft_width) for data in configs.load_dir("sections")
    ]
    if not any(section.start for section in sections):
        raise ConfigError("No start section defined in data/sections")
    return sections


@dataclass
class ShaftGenerator:

    sections: list[Section]
    seed: int | None = None
    placed: list[PlacedSection] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)
        self._starts = [section for section in self.sections if section.start]

    @property
    def bottom(self) -> float:
        return self.placed[-1].bottom if self.placed else 0.0

    def ensure(self, depth: float, lookahead: float = LOOKAHEAD) -> None:
        while self.bottom < depth + lookahead:
            self._append()

    def at(self, depth: float) -> PlacedSection | None:
        for placed in self.placed:
            if placed.top <= depth < placed.bottom:
                return placed
        return None

    def _append(self) -> None:
        top = self.bottom
        if not self.placed:
            section = self._rng.choice(self._starts)
        else:
            section = self._pick(top, self.placed[-1].section.id)
        self.placed.append(PlacedSection(section, top))

    def _pick(self, depth: float, previous_id: str) -> Section:
        candidates = [
            section
            for section in self.sections
            if not section.start
            and section.min_depth <= depth
            and section.id != previous_id
        ]
        if not candidates:
            candidates = [section for section in self.sections if not section.start]
        return self._rng.choice(candidates)
