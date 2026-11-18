from src.strike.map import Sector, TacticalMap

Cell = tuple[int, int]


def _distance(a: Cell, b: Cell) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _closeness(a: Cell, b: Cell) -> tuple[int, int]:
    """Grid distance first, straight-line distance second (prefer straight paths)."""
    return _distance(a, b), (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def edge_cells(tactical_map: TacticalMap) -> list[Cell]:
    cols, rows = tactical_map.cols, tactical_map.rows
    return [
        (x, y)
        for y in range(rows)
        for x in range(cols)
        if x in (0, cols - 1) or y in (0, rows - 1)
    ]


def launch_origins(tactical_map: TacticalMap, target: Sector) -> list[Cell]:
    """Equally close launch points: the map edge or an already destroyed sector."""
    goal = (target.x, target.y)
    destroyed = [(s.x, s.y) for s in tactical_map.sectors if s.destroyed and s is not target]
    candidates = list(dict.fromkeys(destroyed + edge_cells(tactical_map)))
    best = min(_closeness(cell, goal) for cell in candidates)
    return [cell for cell in candidates if _closeness(cell, goal) == best]


def line(start: Cell, end: Cell) -> list[Cell]:
    """Grid cells on the straight line from `start` to `end`, both included (Bresenham)."""
    (x, y), (x1, y1) = start, end
    dx, dy = abs(x1 - x), -abs(y1 - y)
    sx, sy = (1 if x1 > x else -1), (1 if y1 > y else -1)
    error = dx + dy
    cells = [(x, y)]
    while (x, y) != (x1, y1):
        double = 2 * error
        if double >= dy:
            error += dy
            x += sx
        if double <= dx:
            error += dx
            y += sy
        cells.append((x, y))
    return cells


def flight_paths(tactical_map: TacticalMap, target: Sector) -> list[list[Cell]]:
    goal = (target.x, target.y)
    return [line(origin, goal) for origin in launch_origins(tactical_map, target)]


def distance_to_path(sector: Sector, path: list[Cell]) -> int:
    return min(_distance((sector.x, sector.y), cell) for cell in path)
