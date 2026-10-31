import math
from dataclasses import dataclass

from src.strike.config import SectorTypeConfig, StrikeConfig


@dataclass
class Sector:
    id: str
    type: str
    hp: float
    max_hp: float
    destroyed: bool
    x: int
    y: int


class TacticalMap:
    def __init__(self, cols: int, rows: int, sectors: list[Sector]) -> None:
        self.cols = cols
        self.rows = rows
        self.sectors = sectors
        self._by_id = {sector.id: sector for sector in sectors}

    @classmethod
    def from_config(cls, config: StrikeConfig) -> "TacticalMap":
        sectors = [
            Sector(
                id=f"x{x}y{y}",
                type=name,
                hp=config.types[name].hp,
                max_hp=config.types[name].hp,
                destroyed=False,
                x=x,
                y=y,
            )
            for y, row in enumerate(config.layout)
            for x, name in enumerate(row)
        ]
        return cls(config.grid.cols, config.grid.rows, sectors)

    def sector(self, sector_id: str) -> Sector:
        return self._by_id[sector_id]

    def at(self, x: int, y: int) -> Sector | None:
        if not (0 <= x < self.cols and 0 <= y < self.rows):
            return None
        return self.sectors[y * self.cols + x]

    def neighbors(self, sector: Sector) -> list[Sector]:
        return [other for other in self.within(sector, 1) if other is not sector]

    def within(self, sector: Sector, radius: int) -> list[Sector]:
        return [other for other in self.sectors if self.cheb(sector, other) <= radius]

    @staticmethod
    def cheb(a: Sector, b: Sector) -> int:
        return max(abs(a.x - b.x), abs(a.y - b.y))


def destruction_percent(tactical_map: TacticalMap, types: dict[str, SectorTypeConfig]) -> float:
    if all(sector.destroyed for sector in tactical_map.sectors):
        return 100.0
    total = sum(types[sector.type].weight for sector in tactical_map.sectors)
    lost = sum(types[sector.type].weight for sector in tactical_map.sectors if sector.destroyed)
    return min(100.0 * lost / total, math.nextafter(100.0, 0.0))
