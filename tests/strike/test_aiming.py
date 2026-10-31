import pytest

from src.strike.aiming import Slider, aim_window, impact_cell, impact_coord, impact_index
from src.strike.config import AimingConfig, GridConfig
from src.strike.map import Sector

GRID = GridConfig(cols=6, rows=5)
AIMING = AimingConfig(window_cells=2.0, sweep_time=1.2)


def make_sector(x: int, y: int) -> Sector:
    return Sector(id=f"x{x}y{y}", type="t", hp=1.0, max_hp=1.0, destroyed=False, x=x, y=y)


def run(slider: Slider, steps: int, dt: float, sweep_time: float = 1.0) -> None:
    for _ in range(steps):
        slider.update(dt, sweep_time)


def test_full_sweep_reaches_one_then_zero():
    slider = Slider()
    run(slider, 60, 1 / 60)
    assert slider.p == pytest.approx(1.0, abs=1e-9)
    run(slider, 60, 1 / 60)
    assert slider.p == pytest.approx(0.0, abs=1e-9)


def test_starts_at_zero_moving_forward():
    slider = Slider()
    assert slider.p == 0.0
    assert slider.direction == 1
    assert not slider.stopped


def test_step_size_independence():
    fine, coarse = Slider(), Slider()
    run(fine, 72, 1 / 60)
    run(coarse, 36, 1 / 30)
    assert fine.p == pytest.approx(coarse.p, abs=1e-9)
    assert fine.direction == coarse.direction


def test_bounce_inside_one_dt():
    slider = Slider()
    slider.update(0.9, 1.0)
    slider.update(0.3, 1.0)
    assert slider.p == pytest.approx(0.8)
    assert slider.direction == -1


def test_bounce_at_zero_inside_one_dt():
    slider = Slider()
    slider.update(1.0, 1.0)
    slider.update(0.5, 1.0)
    slider.update(0.7, 1.0)
    assert slider.p == pytest.approx(0.2)
    assert slider.direction == 1


def test_small_dt():
    slider = Slider()
    run(slider, 5000, 1e-4)
    assert slider.p == pytest.approx(0.5, abs=1e-9)
    assert slider.direction == 1


def test_large_dt_clamp():
    slider = Slider()
    slider.update(0.25, 1.0)
    assert slider.p == pytest.approx(0.25)
    slider.update(0.25, 0.1)
    assert slider.p == pytest.approx(0.75)
    assert slider.direction == 1


def test_multiple_reflections_in_one_dt():
    slider = Slider()
    slider.update(2.5, 1.0)
    assert slider.p == pytest.approx(0.5)
    assert slider.direction == 1


def test_stop_at_one():
    slider = Slider()
    slider.update(1.0, 1.0)
    slider.stop()
    slider.update(0.3, 1.0)
    assert slider.p == 1.0
    assert slider.stopped


def test_stop_at_zero():
    slider = Slider()
    slider.update(2.0, 1.0)
    slider.stop()
    slider.update(0.3, 1.0)
    assert slider.p == 0.0


def test_stop_at_start_unchanged_by_update():
    slider = Slider()
    slider.stop()
    slider.update(0.5, 1.0)
    assert slider.p == 0.0
    assert slider.direction == 1


def test_stopped_slider_keeps_direction_and_position():
    slider = Slider()
    slider.update(1.4, 1.0)
    p, direction = slider.p, slider.direction
    slider.stop()
    slider.update(0.25, 1.0)
    assert (slider.p, slider.direction) == (p, direction)


@pytest.mark.parametrize(
    ("index", "size", "expected"),
    [
        (2, 6, (1.5, 3.5)),
        (2, 5, (1.5, 3.5)),
        (0, 6, (0.0, 1.5)),
        (0, 5, (0.0, 1.5)),
        (5, 6, (4.5, 6.0)),
        (4, 5, (3.5, 5.0)),
    ],
)
def test_aim_window(index, size, expected):
    assert aim_window(index, size, 2.0) == expected


def test_aim_window_wide_is_clipped_both_sides():
    assert aim_window(2, 5, 10.0) == (0.0, 5.0)


def test_aim_window_zero_width_is_center():
    assert aim_window(3, 6, 0.0) == (3.5, 3.5)


@pytest.mark.parametrize(
    ("coord", "size", "expected"),
    [(0.0, 6, 0), (0.99, 6, 0), (1.0, 6, 1), (5.99, 6, 5), (6.0, 6, 5), (-0.5, 6, 0), (9.0, 6, 5)],
)
def test_impact_index(coord, size, expected):
    assert impact_index(coord, size) == expected


def test_impact_coord_interpolates():
    assert impact_coord((1.5, 3.5), 0.0) == 1.5
    assert impact_coord((1.5, 3.5), 0.5) == 2.5
    assert impact_coord((1.5, 3.5), 1.0) == 3.5


def test_center_press_hits_target():
    target = make_sector(2, 2)
    assert impact_cell(target, 0.5, 0.5, GRID, AIMING) == (2, 2)


def test_zero_on_interior_target_hits_up_left_neighbor():
    assert impact_cell(make_sector(2, 2), 0.0, 0.0, GRID, AIMING) == (1, 1)


def test_one_on_corner_target_hits_itself():
    assert impact_cell(make_sector(5, 4), 1.0, 1.0, GRID, AIMING) == (5, 4)


def test_one_on_interior_target_hits_down_right_neighbor():
    assert impact_cell(make_sector(2, 2), 1.0, 1.0, GRID, AIMING) == (3, 3)


def test_axes_are_independent():
    assert impact_cell(make_sector(2, 2), 0.0, 1.0, GRID, AIMING) == (1, 3)


def test_origin_corner_extremes():
    assert impact_cell(make_sector(0, 0), 0.0, 0.0, GRID, AIMING) == (0, 0)
    assert impact_cell(make_sector(0, 0), 1.0, 1.0, GRID, AIMING) == (1, 1)


def test_impact_never_leaves_grid():
    for tx in range(GRID.cols):
        for ty in range(GRID.rows):
            for px in (0.0, 0.5, 1.0):
                for py in (0.0, 0.5, 1.0):
                    x, y = impact_cell(make_sector(tx, ty), px, py, GRID, AIMING)
                    assert 0 <= x < GRID.cols
                    assert 0 <= y < GRID.rows
