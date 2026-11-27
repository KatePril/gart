from bisect import bisect_right
from dataclasses import dataclass
from typing import Any

from src.core.configs import ConfigError
from src.core.i18n import text

_FILE = "bands.json"


@dataclass(frozen=True)
class Band:
    name_key: str  # translation key of the band name
    from_depth: float

    @property
    def name(self) -> str:
        return text(self.name_key)


class DepthBands:
    """The five named depth bands of the shaft; each has its own palette on the client."""

    def __init__(self, bands: tuple[Band, ...]) -> None:
        self.bands = bands
        self._starts = [band.from_depth for band in bands]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DepthBands":
        items = data.get("bands") if isinstance(data, dict) else None
        if not isinstance(items, list) or not items:
            raise ConfigError(f"{_FILE}: bands must be a non-empty list")
        try:
            bands = tuple(Band(str(item["name"]), float(item["from_depth"])) for item in items)
        except (KeyError, TypeError, ValueError):
            raise ConfigError(f"{_FILE}: every band needs a name and a from_depth") from None
        starts = [band.from_depth for band in bands]
        if starts[0] != 0 or starts != sorted(set(starts)):
            raise ConfigError(f"{_FILE}: from_depth must start at 0 and strictly increase")
        return cls(bands)

    def index_at(self, depth: float) -> int:
        return max(0, bisect_right(self._starts, depth) - 1)

    def name_at(self, depth: float) -> str:
        return self.bands[self.index_at(depth)].name
