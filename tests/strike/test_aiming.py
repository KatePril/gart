import pytest

from src.strike.aiming import Slider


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
