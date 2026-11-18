import pytest

from src.core.configs import ConfigError
from src.core.session import GameSession
from src.fall.progress import ProgressConfig
from src.fall.scene import FallScene
from src.fall.shaft import parse_section

STEP = 1 / 60
MAX_TICKS = 60 * 120  # two minutes of game time is far more than a gate needs


def start_fall(session, **params):
    session.scenes.switch("fall", seed=1, **params)
    return session.scenes.current


def steer_towards_gate(session, fall):
    """Autopilot: holds A/D so the body lines up with the next launch gate."""
    gate = next(g for g in fall.gates.gates if g.depth + g.height >= fall.body.depth)
    offset = gate.x - fall.body.x
    for code in ("KeyA", "KeyD"):
        session.input.key_up(code)
    if offset > 1:
        session.input.key_down("KeyD")
    elif offset < -1:
        session.input.key_down("KeyA")


def fly_to_gate(session, fall):
    fall.invulnerable = 1e9  # this test is about the flow, not about dodging
    for _ in range(MAX_TICKS):
        if session.scenes.current.name != "fall":
            return
        if fall.gate_prompt is not None:
            confirm_launch(session)
            continue
        steer_towards_gate(session, fall)
        session.advance(STEP)
    pytest.fail("never reached a launch gate")


def confirm_launch(session):
    session.input.key_down("Space")
    session.advance(STEP)
    session.input.key_up("Space")


def test_full_fall_ends_in_strike_with_run_result():
    session = GameSession()
    fall = start_fall(session)
    fly_to_gate(session, fall)
    snap = session.scenes.snapshot()
    assert snap["scene"] == "strike"
    result = snap["run_result"]
    assert 250 <= result["depth"] <= 404  # the first gate
    assert result["xp"] >= 25  # passive XP alone: 1 per 10 m
    assert result["tier"] <= 2  # default tier_max
    assert result["lives_left"] == 3
    assert result["power"] == pytest.approx(
        result["xp"] * fall.progress_config.coef(result["tier"])
    )


def test_tier_max_limits_tier_even_with_huge_xp():
    scene = FallScene()
    scene.on_enter(tier_max=1, seed=1)
    scene.progress.xp = 10_000
    assert scene.progress.tier == 1
    assert scene.snapshot()["tier"] == 1
    assert scene.build_result().tier == 1


def test_default_tier_max_is_t2():
    scene = FallScene()
    scene.on_enter(seed=1)
    scene.progress.xp = 10_000
    assert scene.build_result().tier == 2


def test_same_seed_reproduces_the_same_fall():
    results = []
    for _ in range(2):
        session = GameSession()
        fall = start_fall(session)
        fly_to_gate(session, fall)
        results.append(session.scenes.snapshot()["run_result"])
    assert results[0] == results[1]


def test_xp_multiplier_raises_xp_in_result():
    results = {}
    for multiplier in (1.0, 1.5):
        session = GameSession()
        fall = start_fall(session, xp_multiplier=multiplier)
        fly_to_gate(session, fall)
        results[multiplier] = session.scenes.snapshot()["run_result"]["xp"]
    assert results[1.5] > results[1.0]


def test_speed_in_snapshot_follows_formula():
    scene = FallScene()
    scene.on_enter(seed=1)
    scene.body.depth = 400
    cfg = scene.physics_config
    expected = cfg.base_speed + cfg.sqrt_coef * 20
    assert scene.snapshot()["speed"] == pytest.approx(expected)


# --- config and section validation not covered elsewhere ---


def test_progress_config_rejects_bad_passive_meters():
    data = {"tiers": [{"threshold": 0, "coef": 1}], "passive_meters": 0}
    with pytest.raises(ConfigError, match="passive_meters"):
        ProgressConfig.from_dict(data)


def test_section_rejects_star_outside_shaft():
    data = {"id": "x", "length": 10, "stars": [{"x": 50, "y": 2}]}
    with pytest.raises(ConfigError, match="star"):
        parse_section(data, 24.0)


def test_section_rejects_star_outside_section():
    data = {"id": "x", "length": 10, "stars": [{"x": 0, "y": 11}]}
    with pytest.raises(ConfigError, match="star"):
        parse_section(data, 24.0)
