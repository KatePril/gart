import pytest

from src.fall.obstacles import (
    Obstacle,
    ObstacleConfig,
    ObstacleField,
    build_obstacles,
)
from src.fall.physics import FallBody, PhysicsConfig
from src.fall.scene import FallScene
from src.fall.shaft import PlacedSection, Section

CONFIG = ObstacleConfig()


def slab(x=0.0, top=10.0, w=4.0, h=2.0):
    return Obstacle("slab", x, top, w, h)


def test_circle_hits_inside_and_edges():
    box = slab()
    assert box.hits_circle(0, 11, 0.5, 0)
    assert box.hits_circle(2.4, 11, 0.5, 0)  # touches the right side
    assert box.hits_circle(0, 9.6, 0.5, 0)  # touches the top
    assert not box.hits_circle(3.0, 11, 0.5, 0)
    assert not box.hits_circle(0, 8, 0.5, 0)


def test_circle_misses_corner():
    box = slab()
    # Diagonal distance to the corner (2, 10) is ~0.71 > radius 0.5
    assert not box.hits_circle(2.5, 9.5, 0.5, 0)
    assert box.hits_circle(2.3, 9.7, 0.5, 0)


def test_static_obstacle_does_not_move():
    box = slab()
    assert box.center_x(0) == box.center_x(5.3) == 0.0


def test_beam_ping_pong():
    beam = Obstacle("beam", -9, 0, 6, 1.5, x_max=9, speed=6.0)
    assert beam.center_x(0) == -9
    assert beam.center_x(1.5) == pytest.approx(0)
    assert beam.center_x(3.0) == pytest.approx(9)
    assert beam.center_x(4.5) == pytest.approx(0)  # coming back
    assert beam.center_x(6.0) == pytest.approx(-9)


def test_beam_moving_left():
    beam = Obstacle("beam", 9, 0, 6, 1.5, x_max=-9, speed=6.0)
    assert beam.center_x(1.5) == pytest.approx(0)


def test_beam_hit_depends_on_time():
    beam = Obstacle("beam", -9, 10, 6, 1.5, x_max=9, speed=6.0)
    assert beam.hits_circle(-9, 10.5, 0.5, 0.0)
    assert not beam.hits_circle(-9, 10.5, 0.5, 3.0)  # beam is now on the other side


def test_build_obstacles_converts_to_world_coordinates():
    section = Section(
        id="s",
        length=20,
        obstacles=(
            {"type": "slab", "x": 3, "y": 4, "w": 2, "h": 1},
            {
                "type": "beam", "x": -9, "y": 8, "w": 6, "h": 1.5,
                "x_min": -9, "x_max": 9, "speed": 5.0,
            },
        ),
    )
    slab_ob, beam_ob = build_obstacles(PlacedSection(section, top=100))
    assert (slab_ob.kind, slab_ob.top, slab_ob.x) == ("slab", 104, 3)
    assert (beam_ob.top, beam_ob.x, beam_ob.x_max) == (108, -9, 9)


def test_field_sync_is_incremental():
    section = Section(
        id="s", length=10, obstacles=({"type": "slab", "x": 0, "y": 2, "w": 2, "h": 1},)
    )
    placed = [PlacedSection(section, 0), PlacedSection(section, 10)]
    field = ObstacleField(CONFIG)
    field.sync(placed[:1])
    field.sync(placed[:1])
    assert len(field.in_range(0, 100)) == 1
    field.sync(placed)
    assert len(field.in_range(0, 100)) == 2


def test_in_range_includes_obstacle_straddling_the_edge():
    section = Section(
        id="s", length=30, obstacles=({"type": "slab", "x": 0, "y": 5, "w": 2, "h": 8},)
    )
    field = ObstacleField(CONFIG)
    field.sync([PlacedSection(section, 0)])
    assert len(field.in_range(10, 11)) == 1  # slab spans depth 5..13
    assert field.in_range(14, 20) == []
    assert field.in_range(0, 4) == []


def test_collisions_use_body_radius():
    section = Section(
        id="s", length=30, obstacles=({"type": "slab", "x": 0, "y": 10, "w": 4, "h": 2},)
    )
    field = ObstacleField(CONFIG)
    field.sync([PlacedSection(section, 0)])
    assert field.collisions(0, 11, 0)
    assert field.collisions(0, 9.6, 0)  # within radius 0.55 of the top edge
    assert not field.collisions(0, 9.0, 0)


def test_config_from_json():
    from src.core.configs import ConfigLoader

    config = ObstacleConfig.from_dict(ConfigLoader().load("obstacles.json"))
    assert config.net_slow_factor == 0.7
    assert config.net_slow_duration == 2.0
    assert set(config.lethal) == {"slab", "beam"}


# --- slow effect on the body ---


def test_slow_lasts_two_seconds_then_recovers():
    body = FallBody(PhysicsConfig())
    normal = body.speed
    body.apply_slow(0.7, 2.0)
    assert body.speed == pytest.approx(normal * 0.7)
    for _ in range(100):  # 1.67 s
        body.step(1 / 60, 0)
    assert body.speed_factor == 0.7
    for _ in range(30):  # past 2 s
        body.step(1 / 60, 0)
    assert body.speed_factor == 1.0


def test_slow_does_not_stack():
    body = FallBody(PhysicsConfig())
    body.apply_slow(0.7, 2.0)
    body.apply_slow(0.7, 2.0)
    assert body.speed_factor == 0.7


# --- scene integration ---


def scene_with_obstacle(kind):
    scene = FallScene()
    scene.on_enter(seed=1)
    obstacle = next(
        o for o in scene.field.in_range(0, scene.shaft.bottom) if o.kind == kind
    )
    return scene, obstacle


def put_on(scene, obstacle):
    scene.body.depth = obstacle.top + obstacle.h / 2
    scene.body.x = obstacle.center_x(scene.time)


def test_slab_kills():
    scene, obstacle = scene_with_obstacle("slab")
    put_on(scene, obstacle)
    scene.update(1 / 60)
    assert scene.dead
    assert scene.snapshot()["dead"] is True


def test_dead_body_stops_falling():
    scene, obstacle = scene_with_obstacle("slab")
    put_on(scene, obstacle)
    scene.update(1 / 60)
    depth = scene.body.depth
    scene.update(1 / 60)
    assert scene.dead
    assert scene.body.depth == depth


def test_beam_kills():
    scene, obstacle = scene_with_obstacle("beam")
    put_on(scene, obstacle)
    scene.update(1 / 60)
    assert scene.dead


def test_net_slows_but_does_not_kill():
    scene, obstacle = scene_with_obstacle("net")
    put_on(scene, obstacle)
    scene.update(1 / 60)
    assert not scene.dead
    assert scene.body.speed_factor == 0.7
    assert scene.snapshot()["slowed"] is True


def test_snapshot_contains_visible_obstacles():
    scene = FallScene()
    scene.on_enter(seed=1)
    snap = scene.snapshot()
    assert isinstance(snap["obstacles"], list)
    assert all({"kind", "x", "y", "w", "h"} <= set(o) for o in snap["obstacles"])
    assert snap["body_radius"] == 0.55


def test_shaft_grows_while_falling():
    scene = FallScene()
    scene.on_enter(seed=2)
    scene.body.depth = 1000
    scene.body.x = 0
    scene.update(1 / 60)
    assert scene.shaft.bottom >= 1000 + 200


def test_snapshot_keeps_the_torn_net_while_slowed():
    scene = FallScene()
    scene.on_enter(seed=1)
    assert scene.snapshot()["slow_net"] is None
    net = Obstacle(kind="net", x=0.0, top=scene.body.depth, w=12.0, h=3.0)
    scene.field.collisions = lambda x, depth, t: [net]
    scene._resolve_collisions()
    assert scene.slow_net is net
    assert scene.snapshot()["slow_net"] == net.to_dict(scene.time)
    scene.body.slow_timer = 0
    assert scene.snapshot()["slow_net"] is None
