"""What the player learns about a target before firing: the strike outcome and the payoff."""

import copy
from dataclasses import dataclass
from typing import Any

from src.fall.run_result import RunResult
from src.strike import interception, texts
from src.strike.config import StrikeConfig, Trait
from src.strike.forecast import chance_without
from src.strike.map import Sector, TacticalMap
from src.strike.resolution import StrikeReport, resolve_strike


class _AlwaysThrough:
    """Random source that never intercepts: previews show the strike that gets through."""

    def random(self) -> float:
        return 1.0


@dataclass(frozen=True)
class Insight:
    title: str
    facts: tuple[str, ...]  # HP and armor
    strike: tuple[str, ...]  # what this strike does if it gets through
    destroy: str  # what destroying the target gives

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "facts": list(self.facts),
            "strike": list(self.strike),
            "destroy": self.destroy,
        }


def preview_strike(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, run: RunResult
) -> StrikeReport:
    """Resolves a direct hit on a copy of the map, so the real map stays untouched."""
    trial = copy.deepcopy(tactical_map)
    return resolve_strike(trial, target.id, target.id, run, config, _AlwaysThrough())


def _facts(config: StrikeConfig, target: Sector) -> list[str]:
    facts = [texts.INSIGHT_HP.format(hp=round(target.hp), max_hp=round(target.max_hp))]
    armor = config.types[target.type].armor
    if armor:
        facts.append(texts.INSIGHT_ARMOR.format(armor=round(armor * 100)))
    return facts


def _strike_lines(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, report: StrikeReport
) -> list[str]:
    hp_after = next((h["hp_after"] for h in report.hits if h["id"] == target.id), target.hp)
    lines = [texts.INSIGHT_DAMAGE.format(damage=round(target.hp - hp_after))]
    if target.id in report.destroyed:
        lines.append(texts.INSIGHT_KILLS)
    else:
        lines.append(texts.INSIGHT_SURVIVES.format(hp=round(hp_after)))
    others = [sector_id for sector_id in report.destroyed if sector_id != target.id]
    if others:
        names = ", ".join(config.types[tactical_map.sector(i).type].label for i in others)
        lines.append(texts.INSIGHT_CHAIN.format(names=names))
    gain = report.destruction_after - report.destruction_before
    lines.append(texts.INSIGHT_GAIN.format(gain=f"{gain:.1f}"))
    return lines


def _protected_count(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, tier: int
) -> int:
    """Sectors whose interception chance drops once `target` is gone."""
    return sum(
        chance_without(tactical_map, config, sector, tier, target)
        < interception.chance(tactical_map, config, sector, tier)
        for sector in tactical_map.sectors
        if sector is not target and not sector.destroyed
    )


def _unpowered_count(tactical_map: TacticalMap, config: StrikeConfig, target: Sector) -> int:
    air_defense = [
        s for s in tactical_map.sectors
        if not s.destroyed and config.types[s.type].trait is Trait.AIR_COVER
    ]
    powered = [s for s in air_defense if interception.power_factor(tactical_map, config, s) == 1]
    target.destroyed = True
    try:
        return sum(interception.power_factor(tactical_map, config, s) < 1 for s in powered)
    finally:
        target.destroyed = False


def destroy_effect(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, tier: int
) -> str:
    kind = config.types[target.type]
    template = texts.INSIGHT_EFFECTS[kind.trait.value]
    if kind.trait is Trait.AIR_COVER:
        return template.format(count=_protected_count(tactical_map, config, target, tier))
    if kind.trait is Trait.POWER_SUPPLY:
        return template.format(count=_unpowered_count(tactical_map, config, target))
    if kind.trait is Trait.EXPLOSION:
        return template.format(damage=round(kind.explosion_damage))
    return template


def insight(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, run: RunResult
) -> Insight:
    report = preview_strike(tactical_map, config, target, run)
    return Insight(
        title=config.types[target.type].label,
        facts=tuple(_facts(config, target)),
        strike=tuple(_strike_lines(tactical_map, config, target, report)),
        destroy=destroy_effect(tactical_map, config, target, run.tier),
    )
