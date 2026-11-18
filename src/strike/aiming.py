import math

from src.strike.config import AimingConfig, GridConfig
from src.strike.map import Sector


def aim_window(index: int, size: int, window_cells: float) -> tuple[float, float]:
    half = window_cells / 2
    center = index + 0.5
    return max(0.0, center - half), min(float(size), center + half)


class Slider:
    def __init__(self) -> None:
        self.p = 0.0
        self.direction = 1
        self.stopped = False

    def update(self, dt: float, sweep_time: float) -> None:
        if self.stopped:
            return
        unfolded = self.p if self.direction > 0 else 2.0 - self.p
        unfolded = (unfolded + dt / sweep_time) % 2.0
        if unfolded <= 1.0:
            self.p = unfolded
            self.direction = 1
        else:
            self.p = 2.0 - unfolded
            self.direction = -1

    def stop(self) -> None:
        self.stopped = True


def impact_index(coord: float, size: int) -> int:
    return max(0, min(size - 1, math.floor(coord)))


def impact_coord(window: tuple[float, float], p: float) -> float:
    lo, hi = window
    return lo + p * (hi - lo)


def impact_cell(
    target: Sector, px: float, py: float, grid: GridConfig, aiming: AimingConfig
) -> tuple[int, int]:
    x_window = aim_window(target.x, grid.cols, aiming.window_cells)
    y_window = aim_window(target.y, grid.rows, aiming.window_cells)
    return (
        impact_index(impact_coord(x_window, px), grid.cols),
        impact_index(impact_coord(y_window, py), grid.rows),
    )
