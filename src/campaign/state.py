from dataclasses import dataclass, field
from typing import Any

from src.strike.config import StrikeConfig
from src.strike.map import TacticalMap

MAX_DESTRUCTION = 100.0


@dataclass
class CampaignStats:
    attempts: int = 0
    strikes: int = 0
    max_depth: float = 0.0
    total_stars: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempts": self.attempts,
            "strikes": self.strikes,
            "max_depth": self.max_depth,
            "total_stars": self.total_stars,
        }


@dataclass
class CampaignState:
    tactical_map: TacticalMap
    destruction: float
    tier_max: int
    max_lives: int
    mod_unlocked: bool
    stats: CampaignStats = field(default_factory=CampaignStats)

    @classmethod
    def new(cls, config: StrikeConfig) -> "CampaignState":
        return cls(
            tactical_map=TacticalMap.from_config(config),
            destruction=0.0,
            tier_max=config.campaign.tier_max,
            max_lives=config.campaign.max_lives,
            mod_unlocked=config.campaign.mod_unlocked,
        )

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
        }
