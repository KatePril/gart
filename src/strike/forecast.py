from dataclasses import dataclass
from typing import Any

from src.strike import interception, texts
from src.strike.config import StrikeConfig, Trait
from src.strike.map import Sector, TacticalMap


def _percent(value: float) -> str:
    return f"{value * 100:g}%"


@dataclass(frozen=True)
class Forecast:
    """Why a strike at `target` has its interception chance, and how to lower it."""

    chance: float
    lines: tuple[str, ...]
    covering_ids: tuple[str, ...]  # air defense sectors that add to the chance
    tip: str | None = None
    tip_id: str | None = None  # sector the tip suggests to destroy first

    def to_dict(self) -> dict[str, Any]:
        return {
            "chance": self.chance,
            "lines": list(self.lines),
            "covering_ids": list(self.covering_ids),
            "tip": self.tip,
            "tip_id": self.tip_id,
        }


def covering(tactical_map: TacticalMap, config: StrikeConfig, target: Sector) -> list[Sector]:
    if interception.command_lost(tactical_map, config):
        return []  # air defense is off without the command center
    radius = config.interception.coverage_radius
    return [
        sector
        for sector in tactical_map.sectors
        if not sector.destroyed
        and config.types[sector.type].trait is Trait.AIR_COVER
        and tactical_map.cheb(sector, target) <= radius
    ]


def _air_defense_lines(
    tactical_map: TacticalMap, config: StrikeConfig, sectors: list[Sector]
) -> list[str]:
    per_unit = config.interception.coverage_per_air_defense
    powered = [s for s in sectors if interception.power_factor(tactical_map, config, s) == 1.0]
    lines = []
    if powered:
        lines.append(texts.FORECAST_POWERED.format(count=len(powered), each=_percent(per_unit)))
    unpowered = len(sectors) - len(powered)
    if unpowered:
        each = per_unit * config.interception.unpowered_factor
        lines.append(texts.FORECAST_UNPOWERED.format(count=unpowered, each=_percent(each)))
    return lines


def breakdown(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, tier: int
) -> list[str]:
    rules = config.interception
    lines = [texts.FORECAST_BASE.format(value=_percent(rules.base_chance))]
    nearby = covering(tactical_map, config, target)
    if interception.command_lost(tactical_map, config):
        lines.append(texts.FORECAST_COMMAND_LOST)
    elif nearby:
        lines += _air_defense_lines(tactical_map, config, nearby)
    else:
        lines.append(texts.FORECAST_NO_AIR_DEFENSE)
    bonus = config.types[target.type].interception_bonus
    if bonus:
        lines.append(texts.FORECAST_TARGET_BONUS.format(value=_percent(bonus)))
    if tier:
        reduction = _percent(rules.tier_reduction * tier)
        lines.append(texts.FORECAST_TIER.format(tier=tier, value=reduction))
    return lines


def _chance_without(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, tier: int, removed: Sector
) -> float:
    removed.destroyed = True
    try:
        return interception.chance(tactical_map, config, target, tier)
    finally:
        removed.destroyed = False


SUPPORT_TRAITS = (Trait.AIR_COVER, Trait.POWER_SUPPLY)


def best_support_target(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, tier: int, chance: float
) -> tuple[float, Sector] | None:
    """Air defense or generator whose loss lowers the chance at `target` the most."""
    best: tuple[float, Sector] | None = None
    for sector in tactical_map.sectors:
        if sector is target or sector.destroyed:
            continue
        if config.types[sector.type].trait not in SUPPORT_TRAITS:
            continue
        lower = _chance_without(tactical_map, config, target, tier, sector)
        if lower < chance and (best is None or lower < best[0]):
            best = (lower, sector)
    return best


def support_tip(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, tier: int, chance: float
) -> tuple[str, str] | None:
    best = best_support_target(tactical_map, config, target, tier, chance)
    if best is None:
        return None
    lower, sector = best
    label = config.types[sector.type].label
    return texts.FORECAST_SUPPORT_TIP.format(label=label, chance=round(lower * 100)), sector.id


def forecast(
    tactical_map: TacticalMap, config: StrikeConfig, target: Sector, tier: int
) -> Forecast:
    chance = interception.chance(tactical_map, config, target, tier)
    lines = breakdown(tactical_map, config, target, tier)
    lines.append(texts.FORECAST_TOTAL.format(value=round(chance * 100)))
    tip = support_tip(tactical_map, config, target, tier, chance)
    return Forecast(
        chance=chance,
        lines=tuple(lines),
        covering_ids=tuple(s.id for s in covering(tactical_map, config, target)),
        tip=tip[0] if tip else None,
        tip_id=tip[1] if tip else None,
    )
