from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class RunResult:
    tier: int
    xp: float
    stars: int
    depth: float
    power: float
    lives_left: int
    mode: str = "normal"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
