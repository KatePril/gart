import math

import pytest

from src.fall.camera import Camera, CameraConfig
from src.fall.physics import FallBody, PhysicsConfig, fall_speed

CFG = PhysicsConfig()


def test_speed_formula():
    assert fall_speed(0, CFG) == 8.0
    assert fall_speed(100, CFG) == pytest.approx(8 + 1.4 * 10)
    assert fall_speed(400, CFG) == pytest.approx(8 + 1.4 * 20)


def test_speed_with_negative_depth():
    assert fall_speed(-5, CFG) == 8.0


def test_depth_grows_and_accelerates():
    body = FallBody(CFG)
    first = body.speed
    for _ in range(600):
        body.step(1 / 60, 0)
    assert body.depth > 80
    assert body.speed > first


def test_depth_is_frame_rate_independent():
    a, b = FallBody(CFG), FallBody(CFG)
    for _ in range(60):
        a.step(1 / 60, 0)
    for _ in range(120):
        b.step(1 / 120, 0)
    assert a.depth == pytest.approx(b.depth, rel=0.02)


def test_lateral_inertia():
    body = FallBody(CFG)
    for _ in range(10):
        body.step(1 / 60, 1)
    assert body.vx > 0
    moving = body.vx
    body.step(1 / 60, 0)
    assert 0 < body.vx < moving  # decays, does not stop instantly


def test_lateral_speed_capped():
    body = FallBody(CFG)
    for _ in range(300):
        body.step(1 / 60, 1)
        assert body.vx <= CFG.lateral_max_speed


def test_wall_stops_body():
    body = FallBody(CFG)
    for _ in range(600):
        body.step(1 / 60, -1)
    assert body.x == -CFG.shaft_width / 2
    assert body.vx == 0.0


def test_slow_factor_reduces_speed():
    body = FallBody(CFG, depth=100)
    normal = body.speed
    body.speed_factor = 0.7
    assert body.speed == pytest.approx(normal * 0.7)


def test_camera_follows_depth():
    camera = Camera(CameraConfig())
    camera.snap(0)
    for _ in range(120):
        camera.update(1 / 60, 500)
    assert camera.y == pytest.approx(500 + CameraConfig().look_ahead, abs=0.5)


def test_camera_lags_then_converges():
    camera = Camera(CameraConfig())
    camera.snap(0)
    camera.update(1 / 60, 100)
    assert 0 < camera.y < 100
    assert not math.isnan(camera.y)
