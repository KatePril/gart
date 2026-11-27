import random

from src.strike.config import StrikeConfig, Trait
from src.strike.flight import Cell, distance_to_path, flight_paths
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


def _covering_path(
    tactical_map: TacticalMap, config: StrikeConfig, path: list[Cell]
) -> list[Sector]:
    radius = config.interception.coverage_radius
    return [
        air_defense
        for air_defense in _alive_with_trait(tactical_map, config, Trait.AIR_COVER)
        if distance_to_path(air_defense, path) <= radius
    ]


def _cover_value(tactical_map: TacticalMap, config: StrikeConfig, sectors: list[Sector]) -> float:
    per_unit = config.interception.coverage_per_air_defense
    return sum(per_unit * power_factor(tactical_map, config, s) for s in sectors)


def safest_path(tactical_map: TacticalMap, config: StrikeConfig, sector: Sector) -> list[Cell]:
    """Of the equally short flight paths to `sector`, the one least covered by air defense."""
    return min(
        flight_paths(tactical_map, sector),
        key=lambda path: _cover_value(
            tactical_map, config, _covering_path(tactical_map, config, path)
        ),
    )


def covering(tactical_map: TacticalMap, config: StrikeConfig, sector: Sector) -> list[Sector]:
    """Live air defense that reaches the flight path to `sector`, each counted once."""
    if command_lost(tactical_map, config):
        return []  # air defense is off without the command center
    return _covering_path(tactical_map, config, safest_path(tactical_map, config, sector))


def coverage(tactical_map: TacticalMap, config: StrikeConfig, sector: Sector) -> float:
    return _cover_value(tactical_map, config, covering(tactical_map, config, sector))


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
