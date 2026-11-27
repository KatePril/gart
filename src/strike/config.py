from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from src.core.configs import ConfigError
from src.core.i18n import text

COMMAND_TYPE = "command_center"
_FILE = "sectors.json"
DEFAULT_MODE = "normal"
_BLOCKS = ("campaign", "grid", "damage", "interception", "aiming", "types")


class Trait(StrEnum):
    AIR_COVER = "air_cover"
    EXPLOSION = "explosion"
    POWER_SUPPLY = "power_supply"
    COMMAND = "command"
    NONE = "none"


@dataclass(frozen=True)
class SectorTypeConfig:
    label_key: str  # translation key of the sector name
    hp: float
    armor: float
    interception_bonus: float
    trait: Trait
    explosion_damage: float = 0.0

    @property
    def label(self) -> str:
        return text(self.label_key)


@dataclass(frozen=True)
class CampaignConfig:
    tier_max: int
    max_lives: int
    mod_unlocked: bool


@dataclass(frozen=True)
class MilestoneConfig:
    at: float  # destruction percent that triggers the milestone
    tier_max: int = 0  # bonuses are added on top of the current campaign values
    max_lives: int = 0
    unlock_mod: bool = False


@dataclass(frozen=True)
class ModeConfig:
    label_key: str  # translation key of the mode name
    xp_multiplier: float = 1.0
    fixed_lives: int | None = None  # replaces the campaign lives, milestone bonuses included

    @property
    def label(self) -> str:
        return text(self.label_key)


DEFAULT_MODES = {DEFAULT_MODE: ModeConfig(label_key=f"modes.{DEFAULT_MODE}")}


@dataclass(frozen=True)
class GridConfig:
    cols: int
    rows: int


@dataclass(frozen=True)
class DamageConfig:
    damage_per_power: float
    splash_ratio: float


@dataclass(frozen=True)
class InterceptionConfig:
    base_chance: float
    coverage_per_air_defense: float
    coverage_radius: int
    tier_reduction: float
    min_chance: float
    max_chance: float
    power_radius: int
    unpowered_factor: float


@dataclass(frozen=True)
class AimingConfig:
    window_cells: float
    sweep_time: float


@dataclass(frozen=True)
class StrikeConfig:
    campaign: CampaignConfig
    grid: GridConfig
    damage: DamageConfig
    interception: InterceptionConfig
    aiming: AimingConfig
    types: dict[str, SectorTypeConfig]
    layout: tuple[tuple[str, ...], ...]
    milestones: tuple[MilestoneConfig, ...] = ()
    modes: dict[str, ModeConfig] = field(default_factory=lambda: dict(DEFAULT_MODES))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StrikeConfig":
        blocks = {name: _block(data, name) for name in _BLOCKS}
        grid = _parse_grid(blocks["grid"])
        types = _parse_types(blocks["types"])
        layout = _parse_layout(_require(data, "layout", "layout"), grid, types)
        return cls(
            campaign=_parse_campaign(blocks["campaign"]),
            grid=grid,
            damage=_parse_damage(blocks["damage"]),
            interception=_parse_interception(blocks["interception"]),
            aiming=_parse_aiming(blocks["aiming"]),
            types=types,
            layout=layout,
            milestones=_parse_milestones(data.get("milestones", [])),
            modes=_parse_modes(data.get("modes")),
        )


def _fail(path: str, message: str) -> ConfigError:
    return ConfigError(f"{_FILE}: {path} {message}")


def _require(source: Any, key: str, path: str) -> Any:
    if not isinstance(source, dict) or key not in source:
        raise _fail(path, "is missing")
    return source[key]


def _block(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = _require(data, name, name)
    if not isinstance(value, dict):
        raise _fail(name, "must be an object")
    return value


def _number(source: dict[str, Any], key: str, path: str) -> float:
    value = _require(source, key, f"{path}.{key}")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail(f"{path}.{key}", "must be a number")
    return value


def _integer(source: dict[str, Any], key: str, path: str) -> int:
    value = _require(source, key, f"{path}.{key}")
    if isinstance(value, bool) or not isinstance(value, int):
        raise _fail(f"{path}.{key}", "must be an integer")
    return value


def _label(source: dict[str, Any], path: str) -> str:
    label = _require(source, "label", f"{path}.label")
    if not isinstance(label, str):
        raise _fail(f"{path}.label", "must be a string")
    return label


def _positive(source: dict[str, Any], key: str, path: str) -> float:
    value = _number(source, key, path)
    if value <= 0:
        raise _fail(f"{path}.{key}", "must be greater than 0")
    return value


def _non_negative(source: dict[str, Any], key: str, path: str) -> float:
    value = _number(source, key, path)
    if value < 0:
        raise _fail(f"{path}.{key}", "must be at least 0")
    return value


def _fraction(source: dict[str, Any], key: str, path: str) -> float:
    value = _number(source, key, path)
    if not 0 <= value <= 1:
        raise _fail(f"{path}.{key}", "must be within 0..1")
    return value


def _parse_campaign(block: dict[str, Any]) -> CampaignConfig:
    tier_max = _integer(block, "tier_max", "campaign")
    max_lives = _integer(block, "max_lives", "campaign")
    mod_unlocked = _require(block, "mod_unlocked", "campaign.mod_unlocked")
    if tier_max < 0:
        raise _fail("campaign.tier_max", "must be at least 0")
    if max_lives < 1:
        raise _fail("campaign.max_lives", "must be at least 1")
    if not isinstance(mod_unlocked, bool):
        raise _fail("campaign.mod_unlocked", "must be a boolean")
    return CampaignConfig(tier_max, max_lives, mod_unlocked)


def _optional_bonus(block: dict[str, Any], key: str, path: str) -> int:
    if key not in block:
        return 0
    value = _integer(block, key, path)
    if value < 0:
        raise _fail(f"{path}.{key}", "must be at least 0")
    return value


def _parse_milestone(block: Any, index: int) -> MilestoneConfig:
    path = f"milestones[{index}]"
    if not isinstance(block, dict):
        raise _fail(path, "must be an object")
    at = _number(block, "at", path)
    if not 0 < at <= 100:
        raise _fail(f"{path}.at", "must be within (0, 100]")
    unlock_mod = block.get("unlock_mod", False)
    if not isinstance(unlock_mod, bool):
        raise _fail(f"{path}.unlock_mod", "must be a boolean")
    return MilestoneConfig(
        at=at,
        tier_max=_optional_bonus(block, "tier_max", path),
        max_lives=_optional_bonus(block, "max_lives", path),
        unlock_mod=unlock_mod,
    )


def _parse_milestones(items: Any) -> tuple[MilestoneConfig, ...]:
    if not isinstance(items, list):
        raise _fail("milestones", "must be a list")
    milestones = tuple(_parse_milestone(item, index) for index, item in enumerate(items))
    marks = [milestone.at for milestone in milestones]
    if marks != sorted(set(marks)):
        raise _fail("milestones", "must be strictly increasing by 'at'")
    return milestones


def _parse_mode(name: str, block: Any) -> ModeConfig:
    path = f"modes.{name}"
    if not isinstance(block, dict):
        raise _fail(path, "must be an object")
    fixed_lives = None
    if "fixed_lives" in block:
        fixed_lives = _integer(block, "fixed_lives", path)
        if fixed_lives < 1:
            raise _fail(f"{path}.fixed_lives", "must be at least 1")
    return ModeConfig(
        label_key=_label(block, path),
        xp_multiplier=_positive(block, "xp_multiplier", path),
        fixed_lives=fixed_lives,
    )


def _parse_modes(block: Any) -> dict[str, ModeConfig]:
    if block is None:
        return dict(DEFAULT_MODES)
    if not isinstance(block, dict):
        raise _fail("modes", "must be an object")
    modes = {name: _parse_mode(name, value) for name, value in block.items()}
    if DEFAULT_MODE not in modes:
        raise _fail("modes", f"must contain the {DEFAULT_MODE!r} mode")
    return modes


def _parse_grid(block: dict[str, Any]) -> GridConfig:
    cols = _integer(block, "cols", "grid")
    rows = _integer(block, "rows", "grid")
    if cols < 1:
        raise _fail("grid.cols", "must be a positive integer")
    if rows < 1:
        raise _fail("grid.rows", "must be a positive integer")
    return GridConfig(cols, rows)


def _parse_damage(block: dict[str, Any]) -> DamageConfig:
    return DamageConfig(
        damage_per_power=_positive(block, "damage_per_power", "damage"),
        splash_ratio=_non_negative(block, "splash_ratio", "damage"),
    )


def _parse_interception(block: dict[str, Any]) -> InterceptionConfig:
    path = "interception"
    min_chance = _fraction(block, "min_chance", path)
    max_chance = _fraction(block, "max_chance", path)
    if min_chance > max_chance:
        raise _fail("interception.min_chance", "must not exceed interception.max_chance")
    coverage_radius = _integer(block, "coverage_radius", path)
    power_radius = _integer(block, "power_radius", path)
    for key, value in (("coverage_radius", coverage_radius), ("power_radius", power_radius)):
        if value < 0:
            raise _fail(f"{path}.{key}", "must be at least 0")
    return InterceptionConfig(
        base_chance=_non_negative(block, "base_chance", path),
        coverage_per_air_defense=_non_negative(block, "coverage_per_air_defense", path),
        coverage_radius=coverage_radius,
        tier_reduction=_non_negative(block, "tier_reduction", path),
        min_chance=min_chance,
        max_chance=max_chance,
        power_radius=power_radius,
        unpowered_factor=_fraction(block, "unpowered_factor", path),
    )


def _parse_aiming(block: dict[str, Any]) -> AimingConfig:
    return AimingConfig(
        window_cells=_positive(block, "window_cells", "aiming"),
        sweep_time=_positive(block, "sweep_time", "aiming"),
    )


def _parse_type(name: str, block: Any) -> SectorTypeConfig:
    path = f"types.{name}"
    if not isinstance(block, dict):
        raise _fail(path, "must be an object")
    label = _label(block, path)
    raw_trait = _require(block, "trait", f"{path}.trait")
    try:
        trait = Trait(raw_trait)
    except ValueError:
        raise _fail(f"{path}.trait", f"unknown trait {raw_trait!r}") from None
    explosion_damage = 0.0
    if trait is Trait.EXPLOSION:
        explosion_damage = _non_negative(block, "explosion_damage", path)
    return SectorTypeConfig(
        label_key=label,
        hp=_positive(block, "hp", path),
        armor=_fraction(block, "armor", path),
        interception_bonus=_non_negative(block, "interception_bonus", path),
        trait=trait,
        explosion_damage=explosion_damage,
    )


def _parse_types(block: dict[str, Any]) -> dict[str, SectorTypeConfig]:
    return {name: _parse_type(name, value) for name, value in block.items()}


def _parse_layout(
    rows: Any, grid: GridConfig, types: dict[str, SectorTypeConfig]
) -> tuple[tuple[str, ...], ...]:
    if not isinstance(rows, list) or len(rows) != grid.rows:
        raise _fail("layout", f"must have exactly {grid.rows} rows")
    for y, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != grid.cols:
            raise _fail(f"layout[{y}]", f"must have exactly {grid.cols} entries")
        for x, entry in enumerate(row):
            if not isinstance(entry, str) or entry not in types:
                raise _fail(f"layout[{y}][{x}]", f"unknown type {entry!r}")
    commands = sum(entry == COMMAND_TYPE for row in rows for entry in row)
    if commands != 1:
        raise _fail("layout", f"must contain exactly one {COMMAND_TYPE}, found {commands}")
    return tuple(tuple(row) for row in rows)
