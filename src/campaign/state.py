from dataclasses import dataclass, field, fields
from typing import Any

from src.strike.config import DEFAULT_MODE, MilestoneConfig, StrikeConfig
from src.strike.map import Sector, TacticalMap, destruction_percent

MAX_DESTRUCTION = 100.0
MAX_CRATERS = 80


class CampaignStateError(ValueError):
    pass


def _field(data: Any, key: str, path: str) -> Any:
    if not isinstance(data, dict):
        raise CampaignStateError(f"{path or 'state'}: expected an object (key {key})")
    if key not in data:
        raise CampaignStateError(f"{_join(path, key)}: missing key")
    return data[key]


def _typed(data: Any, key: str, path: str, kind: type) -> Any:
    value = _field(data, key, path)
    if not isinstance(value, kind) or (kind is not bool and isinstance(value, bool)):
        raise CampaignStateError(f"{_join(path, key)}: expected {kind.__name__}")
    return value


def _number(data: Any, key: str, path: str) -> float:
    value = _field(data, key, path)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise CampaignStateError(f"{_join(path, key)}: expected a number")
    return value


def _join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def _non_negative(value: float, key: str, path: str) -> None:
    if not value >= 0:
        raise CampaignStateError(f"{_join(path, key)}: must not be negative")


@dataclass
class CampaignStats:
    attempts: int = 0
    strikes: int = 0
    max_depth: float = 0.0
    total_stars: int = 0

    @classmethod
    def from_dict(cls, data: Any) -> "CampaignStats":
        attempts = _typed(data, "attempts", "stats", int)
        strikes = _typed(data, "strikes", "stats", int)
        max_depth = _number(data, "max_depth", "stats")
        total_stars = _typed(data, "total_stars", "stats", int)
        for key, value in (
            ("attempts", attempts),
            ("strikes", strikes),
            ("max_depth", max_depth),
            ("total_stars", total_stars),
        ):
            _non_negative(value, key, "stats")
        return cls(attempts, strikes, max_depth, total_stars)

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempts": self.attempts,
            "strikes": self.strikes,
            "max_depth": self.max_depth,
            "total_stars": self.total_stars,
        }


def _sector_from_dict(data: Any, index: int) -> Sector:
    path = f"sectors[{index}]"
    sector_id = _typed(data, "id", path, str)
    sector_type = _typed(data, "type", path, str)
    hp = _number(data, "hp", path)
    max_hp = _number(data, "max_hp", path)
    destroyed = _typed(data, "destroyed", path, bool)
    x = _typed(data, "x", path, int)
    y = _typed(data, "y", path, int)
    if not hp >= 0:
        raise CampaignStateError(f"{path}.hp: must not be negative")
    if not hp <= max_hp:
        raise CampaignStateError(f"{path}.hp: must not exceed max_hp")
    if destroyed != (hp == 0):
        raise CampaignStateError(f"{path}.destroyed: inconsistent with hp")
    if x < 0 or y < 0:
        raise CampaignStateError(f"{path}.x, y: must not be negative")
    return Sector(sector_id, sector_type, hp, max_hp, destroyed, x, y)


def _milestones_from_dict(items: list[Any]) -> list[float]:
    for index, value in enumerate(items):
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise CampaignStateError(f"milestones_reached[{index}]: expected a number")
    if items != sorted(set(items)):
        raise CampaignStateError("milestones_reached: must be strictly increasing")
    return [float(value) for value in items]


def _mode_from_dict(data: Any, config: StrikeConfig | None) -> str:
    if "mode" not in data:
        return DEFAULT_MODE  # saves made before modes existed
    mode = _typed(data, "mode", "", str)
    if config is not None and mode not in config.modes:
        raise CampaignStateError("mode: unknown mode")
    return mode


def _journal_from_dict(data: Any) -> list[str]:
    if "journal_seen" not in data:
        return []  # saves made before the journal existed
    items = _typed(data, "journal_seen", "", list)
    for index, value in enumerate(items):
        if not isinstance(value, str):
            raise CampaignStateError(f"journal_seen[{index}]: expected a string")
    return list(items)


def _craters_from_dict(data: Any) -> list[dict[str, float]]:
    if "craters" not in data:
        return []  # saves made before craters existed
    craters = []
    for index, item in enumerate(_typed(data, "craters", "", list)):
        path = f"craters[{index}]"
        crater = {key: float(_number(item, key, path)) for key in ("x", "y", "r")}
        _non_negative(crater["r"], "r", path)
        craters.append(crater)
    return craters


def _check_unique(sectors: list[Sector]) -> None:
    ids: set[str] = set()
    positions: set[tuple[int, int]] = set()
    for index, sector in enumerate(sectors):
        if sector.id in ids:
            raise CampaignStateError(f"sectors[{index}].id: duplicate id {sector.id!r}")
        if (sector.x, sector.y) in positions:
            raise CampaignStateError(f"sectors[{index}].x, y: duplicate position")
        ids.add(sector.id)
        positions.add((sector.x, sector.y))


def _map_from_sectors(sectors: list[Sector]) -> TacticalMap:
    if not sectors:
        raise CampaignStateError("sectors: must not be empty")
    cols = max(sector.x for sector in sectors) + 1
    rows = max(sector.y for sector in sectors) + 1
    row_major = [(index % cols, index // cols) for index in range(len(sectors))]
    if len(sectors) != cols * rows or [(s.x, s.y) for s in sectors] != row_major:
        raise CampaignStateError("sectors: must form a full grid in row-major order")
    return TacticalMap(cols, rows, sectors)


@dataclass(eq=False)
class CampaignState:
    tactical_map: TacticalMap
    destruction: float
    tier_max: int
    max_lives: int
    mod_unlocked: bool
    stats: CampaignStats = field(default_factory=CampaignStats)
    milestones_reached: list[float] = field(default_factory=list)
    mode: str = DEFAULT_MODE
    journal_seen: list[str] = field(default_factory=list)
    craters: list[dict[str, float]] = field(default_factory=list)  # x, y, r in cell units

    @classmethod
    def new(cls, config: StrikeConfig) -> "CampaignState":
        return cls(
            tactical_map=TacticalMap.from_config(config),
            destruction=0.0,
            tier_max=config.campaign.tier_max,
            max_lives=config.campaign.max_lives,
            mod_unlocked=config.campaign.mod_unlocked,
        )

    @classmethod
    def from_dict(cls, data: Any, config: StrikeConfig | None = None) -> "CampaignState":
        destruction = _number(data, "destruction", "")
        raw_sectors = _typed(data, "sectors", "", list)
        tier_max = _typed(data, "tier_max", "", int)
        max_lives = _typed(data, "max_lives", "", int)
        mod_unlocked = _typed(data, "mod_unlocked", "", bool)
        stats = CampaignStats.from_dict(_field(data, "stats", ""))
        reached = _milestones_from_dict(_typed(data, "milestones_reached", "", list))
        mode = _mode_from_dict(data, config)
        journal_seen = _journal_from_dict(data)
        craters = _craters_from_dict(data)
        if max_lives < 1:
            raise CampaignStateError("max_lives: must be at least 1")
        if tier_max < 0:
            raise CampaignStateError("tier_max: must not be negative")
        if not 0 <= destruction <= MAX_DESTRUCTION:
            raise CampaignStateError("destruction: must be within 0..100")
        if reached and reached[-1] > destruction:
            raise CampaignStateError("milestones_reached: must not exceed destruction")
        sectors = [_sector_from_dict(item, index) for index, item in enumerate(raw_sectors)]
        _check_unique(sectors)
        tactical_map = _map_from_sectors(sectors)
        if config is not None:
            for index, sector in enumerate(sectors):
                if sector.type not in config.types:
                    raise CampaignStateError(f"sectors[{index}].type: unknown type")
            if abs(destruction - destruction_percent(tactical_map)) > 1e-6:
                raise CampaignStateError("destruction: inconsistent with sectors")
            expected = [m.at for m in config.milestones if m.at <= destruction]
            if reached != expected:
                raise CampaignStateError("milestones_reached: inconsistent with destruction")
        return cls(
            tactical_map=tactical_map,
            destruction=float(destruction),
            tier_max=tier_max,
            max_lives=max_lives,
            mod_unlocked=mod_unlocked,
            stats=stats,
            milestones_reached=reached,
            mode=mode,
            journal_seen=journal_seen,
            craters=craters,
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CampaignState):
            return NotImplemented
        return self.to_dict() == other.to_dict()

    @property
    def has_progress(self) -> bool:
        return self.stats.attempts > 0

    def copy_from(self, other: "CampaignState") -> None:
        """Takes over every field of `other`, so scenes holding this object see the change."""
        for item in fields(self):
            setattr(self, item.name, getattr(other, item.name))

    def restart(self, config: StrikeConfig) -> None:
        mode = self.mode
        self.copy_from(CampaignState.new(config))
        self.mode = mode

    @property
    def complete(self) -> bool:
        return all(sector.destroyed for sector in self.tactical_map.sectors)

    def record_launch(self) -> None:
        self.stats.attempts += 1

    def record_strike(self, depth: float, stars: int) -> None:
        self.stats.strikes += 1
        self.stats.max_depth = max(self.stats.max_depth, depth)
        self.stats.total_stars += stars

    def update_destruction(self, value: float) -> None:
        self.destruction = min(MAX_DESTRUCTION, max(self.destruction, value))

    def fall_params(self, config: StrikeConfig) -> dict[str, Any]:
        """Fall phase parameters for the next launch under the current mode."""
        mode = config.modes[self.mode]
        return {
            "tier_max": self.tier_max,
            "max_lives": mode.fixed_lives or self.max_lives,
            "mod_unlocked": self.mod_unlocked,
            "xp_multiplier": mode.xp_multiplier,
            "mode": self.mode,
        }

    def next_mode(self, config: StrikeConfig) -> None:
        names = list(config.modes)
        index = names.index(self.mode) if self.mode in names else -1
        self.mode = names[(index + 1) % len(names)]

    def add_crater(self, x: float, y: float, r: float) -> None:
        self.craters.append({"x": x, "y": y, "r": r})
        del self.craters[:-MAX_CRATERS]  # the oldest craters fade first

    def mark_seen(self, entry_id: str) -> None:
        if entry_id not in self.journal_seen:
            self.journal_seen.append(entry_id)

    def apply_milestones(self, milestones: tuple[MilestoneConfig, ...]) -> list[MilestoneConfig]:
        """Grants every milestone the destruction has reached; returns the new ones."""
        granted = []
        for milestone in milestones:
            if milestone.at > self.destruction or milestone.at in self.milestones_reached:
                continue
            self.tier_max += milestone.tier_max
            self.max_lives += milestone.max_lives
            self.mod_unlocked = self.mod_unlocked or milestone.unlock_mod
            self.milestones_reached.append(milestone.at)
            granted.append(milestone)
        return granted

    def to_dict(self) -> dict[str, Any]:
        return {
            "destruction": self.destruction,
            "sectors": [
                {
                    "id": sector.id,
                    "type": sector.type,
                    "hp": sector.hp,
                    "max_hp": sector.max_hp,
                    "destroyed": sector.destroyed,
                    "x": sector.x,
                    "y": sector.y,
                }
                for sector in self.tactical_map.sectors
            ],
            "tier_max": self.tier_max,
            "max_lives": self.max_lives,
            "mod_unlocked": self.mod_unlocked,
            "stats": self.stats.to_dict(),
            "milestones_reached": list(self.milestones_reached),
            "mode": self.mode,
            "journal_seen": list(self.journal_seen),
            "craters": [dict(crater) for crater in self.craters],
        }
