import math
from dataclasses import dataclass
from typing import Any

from src.core.configs import ConfigError
from src.core.i18n import text


@dataclass(frozen=True)
class TierConfig:
    threshold: float
    coef: float
    name_key: str = ""  # translation key of the tier name

    @property
    def name(self) -> str:
        return text(self.name_key) if self.name_key else ""


@dataclass(frozen=True)
class ProgressConfig:
    tiers: tuple[TierConfig, ...]
    star_xp: float = 10
    pickup_radius: float = 1.0
    passive_xp: float = 1
    passive_meters: float = 10

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProgressConfig":
        tiers = tuple(
            TierConfig(t["threshold"], t["coef"], t.get("name", "")) for t in data["tiers"]
        )
        if not tiers or tiers[0].threshold != 0:
            raise ConfigError("tiers.json: the first tier must start at XP 0")
        thresholds = [tier.threshold for tier in tiers]
        if thresholds != sorted(set(thresholds)):
            raise ConfigError("tiers.json: thresholds must be strictly increasing")
        if data.get("passive_meters", 10) <= 0:
            raise ConfigError("tiers.json: passive_meters must be positive")
        return cls(
            tiers=tiers,
            star_xp=data.get("star_xp", 10),
            pickup_radius=data.get("pickup_radius", 1.0),
            passive_xp=data.get("passive_xp", 1),
            passive_meters=data.get("passive_meters", 10),
        )

    @property
    def top_tier(self) -> int:
        return len(self.tiers) - 1

    def clamp_tier(self, tier: int) -> int:
        return max(0, min(tier, self.top_tier))

    def tier_for_xp(self, xp: float, tier_max: int) -> int:
        """Highest tier whose threshold is reached, never above `tier_max`."""
        tier = 0
        for index, config in enumerate(self.tiers):
            if xp >= config.threshold:
                tier = index
        return min(tier, self.clamp_tier(tier_max))

    def coef(self, tier: int) -> float:
        return self.tiers[self.clamp_tier(tier)].coef

    def power(self, xp: float, tier: int) -> float:
        return xp * self.coef(tier)


class RunProgress:

    def __init__(
        self, config: ProgressConfig, tier_max: int = 2, xp_multiplier: float = 1.0
    ) -> None:
        self.config = config
        self.tier_max = config.clamp_tier(tier_max)
        self.xp_multiplier = xp_multiplier
        self.xp = 0.0
        self.stars = 0
        self._passive_units = 0

    @property
    def tier(self) -> int:
        return self.config.tier_for_xp(self.xp, self.tier_max)

    @property
    def power(self) -> float:
        return self.config.power(self.xp, self.tier)

    @property
    def tier_name(self) -> str:
        return self.config.tiers[self.tier].name

    @property
    def next_tier_xp(self) -> float | None:
        """XP threshold of the next tier this run can reach, None at the cap."""
        if self.tier >= self.tier_max:
            return None
        return self.config.tiers[self.tier + 1].threshold

    def add_stars(self, count: int) -> None:
        self.stars += count
        self.xp += count * self.config.star_xp * self.xp_multiplier

    def _units_at(self, depth: float) -> int:
        return math.floor(max(depth, 0.0) / self.config.passive_meters)

    def _units_xp(self, units: int) -> float:
        return units * self.config.passive_xp * self.xp_multiplier

    def update_depth(self, depth: float) -> None:
        units = self._units_at(depth)
        if units > self._passive_units:
            self.xp += self._units_xp(units - self._passive_units)
            self._passive_units = units

    def lose_tier(self, checkpoint: float = 0.0) -> None:
        """Back to the checkpoint: only its depth XP is kept, one tier lower at most."""
        lower = max(self.tier - 1, 0)
        self._passive_units = self._units_at(checkpoint)
        depth_xp = self._units_xp(self._passive_units)
        if self.config.tier_for_xp(depth_xp, self.tier_max) > lower:
            depth_xp = self.config.tiers[lower].threshold
        self.xp = depth_xp
