import random
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from src.fall.run_result import RunResult
from src.strike import interception
from src.strike.config import StrikeConfig
from src.strike.map import Sector, TacticalMap, destruction_percent
from src.strike.traits import TraitContext, fire_trait

SOURCE_DIRECT = "direct"
SOURCE_SPLASH = "splash"


@dataclass
class StrikeReport:
    target_id: str | None
    impact_id: str | None
    chance: float | None
    intercepted: bool | None
    direct_damage: float
    destruction_before: float
    destruction_after: float
    hits: list[dict[str, Any]] = field(default_factory=list)
    destroyed: list[str] = field(default_factory=list)
    traits: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_id": self.target_id,
            "impact_id": self.impact_id,
            "chance": self.chance,
            "intercepted": self.intercepted,
            "direct_damage": self.direct_damage,
            "hits": [dict(hit) for hit in self.hits],
            "destroyed": list(self.destroyed),
            "traits": [dict(trait) for trait in self.traits],
            "destruction_before": self.destruction_before,
            "destruction_after": self.destruction_after,
        }


def direct_damage(run_result: RunResult, config: StrikeConfig) -> float:
    return run_result.power * config.damage.damage_per_power


def splash_pool(run_result: RunResult, config: StrikeConfig) -> float:
    return direct_damage(run_result, config) * config.damage.splash_ratio


def no_strike_report(tactical_map: TacticalMap, config: StrikeConfig) -> StrikeReport:
    percent = destruction_percent(tactical_map, config.types)
    return StrikeReport(None, None, None, None, 0.0, percent, percent)


class _Resolution:
    def __init__(self, tactical_map: TacticalMap, config: StrikeConfig, report: StrikeReport):
        self.tactical_map = tactical_map
        self.config = config
        self.report = report
        self.queue: deque[Sector] = deque()
        before = frozenset(sector.id for sector in tactical_map.sectors if sector.destroyed)
        self.context = TraitContext(tactical_map, config, self.damage, destroyed_before=before)

    def damage(self, sector: Sector, amount: float, source: str, armored: bool) -> bool:
        if sector.destroyed:
            return False
        if armored:
            amount *= 1.0 - self.config.types[sector.type].armor
        if amount <= 0:
            return False
        sector.hp = min(sector.max_hp, max(0.0, sector.hp - amount))
        if sector.hp <= 0:
            sector.hp = 0.0
            sector.destroyed = True
            self.report.destroyed.append(sector.id)
        self.report.hits.append(
            {"id": sector.id, "damage": amount, "hp_after": sector.hp, "source": source}
        )
        return sector.destroyed

    def hit(self, sector: Sector, amount: float, source: str, armored: bool) -> None:
        if self.damage(sector, amount, source, armored):
            self.queue.append(sector)

    def splash(self, impact: Sector, pool: float) -> None:
        neighbors = self.tactical_map.neighbors(impact)
        if not neighbors:
            return
        share = pool / len(neighbors)
        for neighbor in neighbors:
            self.hit(neighbor, share, SOURCE_SPLASH, armored=True)

    def drain(self) -> None:
        while self.queue:
            outcome = fire_trait(self.context, self.queue.popleft())
            if outcome is not None:
                self.report.traits.append(outcome.event)
                self.queue.extend(outcome.destroyed)


def resolve_strike(
    tactical_map: TacticalMap,
    target_id: str,
    impact_id: str,
    run_result: RunResult,
    config: StrikeConfig,
    rng: random.Random,
) -> StrikeReport:
    target = tactical_map.sector(target_id)
    impact = tactical_map.sector(impact_id)
    before = destruction_percent(tactical_map, config.types)
    chance = interception.chance(tactical_map, config, target, run_result.tier)
    intercepted = interception.roll(rng, chance)
    report = StrikeReport(target_id, impact_id, chance, intercepted, 0.0, before, before)
    if intercepted:
        return report
    nominal = direct_damage(run_result, config)
    resolution = _Resolution(tactical_map, config, report)
    resolution.hit(impact, nominal, SOURCE_DIRECT, armored=False)
    report.direct_damage = sum(
        (hit["damage"] for hit in report.hits if hit["source"] == SOURCE_DIRECT), 0.0
    )
    resolution.splash(impact, splash_pool(run_result, config))
    resolution.drain()
    report.destruction_after = destruction_percent(tactical_map, config.types)
    return report
