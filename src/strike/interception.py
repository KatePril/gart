import random

from src.strike.config import StrikeConfig, Trait
from src.strike.map import Sector, TacticalMap


def _alive_with_trait(
    tactical_map: TacticalMap, config: StrikeConfig, trait: Trait
) -> list[Sector]:
    return [
        sector
        for sector in tactical_map.sectors
        if not sector.destroyed and config.types[sector.type].trait is trait
    ]


def command_lost(tactical_map: TacticalMap, config: StrikeConfig) -> bool:
    return any(
        sector.destroyed and config.types[sector.type].trait is Trait.COMMAND
        for sector in tactical_map.sectors
    )


def power_factor(tactical_map: TacticalMap, config: StrikeConfig, air_defense: Sector) -> float:
    rules = config.interception
    for generator in _alive_with_trait(tactical_map, config, Trait.POWER_SUPPLY):
        if tactical_map.cheb(generator, air_defense) <= rules.power_radius:
            return 1.0
    return rules.unpowered_factor


def coverage(tactical_map: TacticalMap, config: StrikeConfig, sector: Sector) -> float:
    if command_lost(tactical_map, config):
        return 0.0
    rules = config.interception
    return sum(
        rules.coverage_per_air_defense * power_factor(tactical_map, config, air_defense)
        for air_defense in _alive_with_trait(tactical_map, config, Trait.AIR_COVER)
        if tactical_map.cheb(air_defense, sector) <= rules.coverage_radius
    )


def raw_chance(
    tactical_map: TacticalMap, config: StrikeConfig, sector: Sector, tier: int
) -> float:
    rules = config.interception
    return (
        rules.base_chance
        + config.types[sector.type].interception_bonus
        + coverage(tactical_map, config, sector)
        - rules.tier_reduction * tier
    )


def chance(tactical_map: TacticalMap, config: StrikeConfig, sector: Sector, tier: int) -> float:
    rules = config.interception
    raw = raw_chance(tactical_map, config, sector, tier)
    return max(rules.min_chance, min(rules.max_chance, raw))


def roll(rng: random.Random, probability: float) -> bool:
    return rng.random() < probability
