import pytest

from src.core.loop import PHYSICS_STEP, FixedStepLoop


def make_loop(**kwargs):
    calls: list[float] = []
    return FixedStepLoop(calls.append, **kwargs), calls


def test_runs_whole_steps_and_keeps_remainder():
    loop, calls = make_loop()
    assert loop.advance(PHYSICS_STEP * 2.5) == 2
    assert calls == [PHYSICS_STEP, PHYSICS_STEP]
    assert loop.alpha == pytest.approx(0.5)


def test_small_frames_accumulate():
    loop, calls = make_loop()
    assert loop.advance(PHYSICS_STEP * 0.6) == 0
    assert loop.advance(PHYSICS_STEP * 0.6) == 1
    assert len(calls) == 1


def test_step_count_independent_of_frame_rate():
    fast, fast_calls = make_loop()
    slow, slow_calls = make_loop()
    for _ in range(120):
        fast.advance(1 / 120)
    for _ in range(30):
        slow.advance(1 / 30)
    assert len(fast_calls) == len(slow_calls) == 60


def test_long_frame_is_clamped():
    loop, calls = make_loop()
    loop.advance(10.0)
    assert len(calls) == int(0.25 / PHYSICS_STEP)


def test_negative_delta_ignored():
    loop, calls = make_loop()
    assert loop.advance(-1.0) == 0
    assert calls == []


def test_invalid_step():
    with pytest.raises(ValueError):
        FixedStepLoop(lambda dt: None, step=0)
