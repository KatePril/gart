from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

from src.strike.config import StrikeConfig, Trait
from src.strike.map import Sector, TacticalMap

SOURCE_EXPLOSION = "explosion"

DamageFn = Callable[[Sector, float, str, bool], bool]


@dataclass
class TraitContext:
    tactical_map: TacticalMap
    config: StrikeConfig
    damage: DamageFn
    fired: set[str] = field(default_factory=set)
    destroyed_before: frozenset[str] = frozenset()


@dataclass
class TraitOutcome:
    event: dict[str, Any]
    destroyed: list[Sector] = field(default_factory=list)


Handler = Callable[[TraitContext, Sector], TraitOutcome]


def _event(sector: Sector, trait: Trait, name: str, **extra: Any) -> dict[str, Any]:
    return {"id": sector.id, "trait": str(trait), "event": name, **extra}


def _explosion(context: TraitContext, sector: Sector) -> TraitOutcome:
    total = context.config.types[sector.type].explosion_damage
    neighbors = context.tactical_map.neighbors(sector)
    share = total / len(neighbors) if neighbors else 0.0
    destroyed = [
        neighbor
        for neighbor in neighbors
        if context.damage(neighbor, share, SOURCE_EXPLOSION, True)
    ]
    event = _event(sector, Trait.EXPLOSION, "explosion", damage=total)
    return TraitOutcome(event, destroyed)


def _powered(context: TraitContext, air_defense: Sector) -> bool:
    radius = context.config.interception.power_radius
    return any(
        context.config.types[generator.type].trait is Trait.POWER_SUPPLY
        and generator.id not in context.fired
        and generator.id not in context.destroyed_before
        and context.tactical_map.cheb(generator, air_defense) <= radius
        for generator in context.tactical_map.sectors
    )


def _power_supply(context: TraitContext, sector: Sector) -> TraitOutcome:
    radius = context.config.interception.power_radius
    unpowered = [
        air_defense.id
        for air_defense in context.tactical_map.within(sector, radius)
        if not air_defense.destroyed
        and context.config.types[air_defense.type].trait is Trait.AIR_COVER
        and not _powered(context, air_defense)
    ]
    return TraitOutcome(_event(sector, Trait.POWER_SUPPLY, "power_lost", unpowered=unpowered))


def _air_cover(context: TraitContext, sector: Sector) -> TraitOutcome:
    return TraitOutcome(_event(sector, Trait.AIR_COVER, "air_cover_lost"))


def _command(context: TraitContext, sector: Sector) -> TraitOutcome:
    return TraitOutcome(_event(sector, Trait.COMMAND, "command_lost"))


def _passive(context: TraitContext, sector: Sector) -> TraitOutcome:
    return TraitOutcome(_event(sector, Trait.NONE, "destroyed"))


TRAIT_HANDLERS: Mapping[Trait, Handler] = MappingProxyType(
    {
        Trait.AIR_COVER: _air_cover,
        Trait.EXPLOSION: _explosion,
        Trait.POWER_SUPPLY: _power_supply,
        Trait.COMMAND: _command,
        Trait.NONE: _passive,
    }
)


def fire_trait(context: TraitContext, sector: Sector) -> TraitOutcome | None:
    if sector.id in context.fired:
        return None
    context.fired.add(sector.id)
    handler = TRAIT_HANDLERS[context.config.types[sector.type].trait]
    return handler(context, sector)
