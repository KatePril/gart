import pytest

from src.campaign.scene import HubScene
from src.core.configs import ConfigError, ConfigLoader
from src.core.input import Action
from src.core.scenes import SceneManager
from src.fall.gates import Gate, GateConfig, GateTrack
from src.fall.obstacles import Obstacle, ObstacleConfig, ObstacleField
from src.fall.run_result import RunResult
from src.fall.scene import FallScene
from src.fall.shaft import PlacedSection, Section
from src.strike.scene import StrikeScene

STEP = 1 / 60
CONFIG = GateConfig()


def track(seed=1):
    return GateTrack(CONFIG, shaft_width=24.0, seed=seed)


# --- gate placement ---


def test_shipped_config():
    config = GateConfig.from_dict(ConfigLoader().load("gates.json"))
    assert (config.min_gap, config.max_gap) == (250, 400)


def test_gap_between_gates_is_800_to_1500():
    for seed in range(30):
        gates = track(seed)
        gates.ensure(20000)
        depths = [0.0] + [g.depth for g in gates.gates]
        for above, below in zip(depths, depths[1:], strict=False):
            assert 800 <= below - above <= 1500


def test_first_gate_is_within_800_to_1500():
    for seed in range(30):
        gates = track(seed)
        gates.ensure(0)
        assert 800 <= gates.gates[0].depth <= 1500


def test_ensure_reaches_requested_depth_and_is_idempotent():
    gates = track()
    gates.ensure(5000)
    assert gates.gates[-1].depth >= 5000
    count = len(gates.gates)
    gates.ensure(5000)
    assert len(gates.gates) == count


def test_same_seed_same_gates():
    a, b = track(7), track(7)
    a.ensure(8000)
    b.ensure(8000)
    assert a.gates == b.gates


def test_gate_fits_inside_shaft():
    gates = track()
    gates.ensure(30000)
    for gate in gates.gates:
        assert -12 <= gate.x - gate.width / 2
        assert gate.x + gate.width / 2 <= 12


def test_bands_surround_each_gate():
    gates = track()
    gates.ensure(0)
    gate = gates.gates[0]
    (start, end), *_ = gates.bands()
    assert start == gate.depth - CONFIG.clear_margin
    assert end == gate.depth + gate.height + CONFIG.clear_margin


# --- hit detection ---


def test_gate_contains_edges():
    gate = Gate(depth=1000, x=2, width=10, height=4)
    assert gate.contains(2, 1002)
    assert gate.contains(-3, 1000)  # left edge, top edge
    assert gate.contains(7, 1004)  # right edge, bottom edge
    assert not gate.contains(7.1, 1002)
    assert not gate.contains(2, 999.9)
    assert not gate.contains(2, 1004.1)


def test_track_hit_finds_right_gate():
    gates = track()
    gates.ensure(4000)
    for gate in gates.gates:
        assert gates.hit(gate.x, gate.depth + 1) is gate
        assert gates.hit(gate.x + 20, gate.depth + 1) is None
    assert gates.hit(0, 5) is None


def test_hit_before_any_gate_is_none():
    gates = track()
    gates.ensure(0)
    assert gates.hit(0, 0) is None


def test_in_range():
    gates = track()
    gates.ensure(3000)
    gate = gates.gates[0]
    assert gates.in_range(gate.depth - 10, gate.depth + 10) == [gate]
    assert gates.in_range(0, 10) == []


def test_config_validation():
    with pytest.raises(ConfigError):
        GateConfig.from_dict({"min_gap": 900, "max_gap": 800})
    with pytest.raises(ConfigError):
        GateConfig.from_dict({"width": 0})


# --- obstacle exclusion around gates ---


def test_blocked_band_skips_obstacles():
    section = Section(
        id="s",
        length=40,
        obstacles=(
            {"type": "slab", "x": 0, "y": 2, "w": 2, "h": 2},
            {"type": "slab", "x": 0, "y": 20, "w": 2, "h": 2},
        ),
    )
    field = ObstacleField(ObstacleConfig())
    field.sync([PlacedSection(section, 0)], blocked=[(15.0, 30.0)])
    remaining = field.in_range(0, 100)
    assert [o.top for o in remaining] == [2]


def test_obstacle_touching_band_edge_is_removed_only_if_overlapping():
    field = ObstacleField(ObstacleConfig())
    section = Section(
        id="s", length=40, obstacles=({"type": "slab", "x": 0, "y": 10, "w": 2, "h": 5},)
    )
    field.sync([PlacedSection(section, 0)], blocked=[(15.0, 20.0)])
    assert len(field.in_range(0, 100)) == 1  # ends exactly at the band start
    assert isinstance(field.in_range(0, 100)[0], Obstacle)


def test_scene_has_no_obstacles_near_gates():
    scene = FallScene()
    scene.on_enter(seed=3)
    scene.invulnerable = 1e9
    scene.body.depth = 6000
    scene.update(STEP)
    for gate in scene.gates.gates:
        if gate.depth > scene.shaft.bottom:
            continue
        start = gate.depth - scene.gate_config.clear_margin
        end = gate.depth + gate.height + scene.gate_config.clear_margin
        assert scene.field.in_range(start + 0.01, end - 0.01) == []


# --- launch and RunResult ---


def make_game(**params):
    manager = SceneManager()
    fall = FallScene()
    manager.register(fall)
    manager.register(StrikeScene())
    manager.switch("fall", seed=1, **params)
    return manager, fall


def into_gate(fall, offset=1.0, dx=0.0):
    gate = fall.gates.gates[0]
    fall.invulnerable = 1e9
    fall.body.depth = gate.depth + offset
    fall.body.x = gate.x + dx
    return gate


def enter_gate(manager):
    """Flies into the gate and confirms the launch prompt."""
    manager.update(STEP)
    manager.handle_input({Action.CONFIRM}, 0)


def test_entering_gate_switches_to_strike_with_run_result():
    manager, fall = make_game()
    fall.progress.xp = 150
    fall.progress.stars = 4
    gate = into_gate(fall)
    enter_gate(manager)
    assert manager.current.name == "strike"
    result = manager.snapshot()["run_result"]
    assert set(result) == {"tier", "xp", "stars", "depth", "power", "lives_left", "mode"}
    assert result["tier"] == 1
    assert result["stars"] == 4
    assert result["lives_left"] == 3
    assert result["mode"] == "normal"
    assert result["depth"] == pytest.approx(gate.depth, abs=gate.height)
    assert result["power"] == pytest.approx(result["xp"] * 1.5)


def test_missing_the_gate_does_not_launch():
    manager, fall = make_game()
    into_gate(fall, dx=15.0)
    manager.update(STEP)
    assert manager.current.name == "fall"


def test_flying_past_the_gate_continues_the_fall():
    manager, fall = make_game()
    gate = fall.gates.gates[0]
    fall.invulnerable = 1e9
    fall.body.depth = gate.depth + gate.height + 5
    fall.body.x = gate.x
    manager.update(STEP)
    assert manager.current.name == "fall"


def test_dead_player_cannot_launch():
    manager, fall = make_game()
    into_gate(fall)
    fall.invulnerable = 0
    fall.dead = True
    fall.death_timer = 10
    manager.update(STEP)
    assert manager.current.name == "fall"


def test_mode_is_passed_into_result():
    manager, fall = make_game(mode="hardcore", max_lives=1, xp_multiplier=1.5)
    into_gate(fall)
    enter_gate(manager)
    result = manager.snapshot()["run_result"]
    assert result["mode"] == "hardcore"
    assert result["lives_left"] == 1


def test_lives_left_reflects_deaths():
    manager, fall = make_game()
    fall.lives = 2
    into_gate(fall)
    enter_gate(manager)
    assert manager.snapshot()["run_result"]["lives_left"] == 2


def test_strike_report_returns_to_hub_and_new_fall_starts_clean():
    manager, fall = make_game()
    manager.register(HubScene())
    into_gate(fall)
    enter_gate(manager)
    assert manager.current.name == "strike"
    for expected in ("aim_x", "aim_y", "report"):
        manager.handle_input({Action.CONFIRM}, 0)
        assert manager.snapshot()["phase"] == expected
    manager.handle_input({Action.CONFIRM}, 0)
    assert manager.current.name == "hub"
    manager.handle_input({Action.CONFIRM}, 0)
    assert manager.current.name == "fall"
    assert fall.body.depth == 0
    assert fall.progress.xp == 0


def test_run_result_dataclass():
    result = RunResult(tier=2, xp=300.0, stars=5, depth=1000.0, power=600.0, lives_left=2)
    assert result.mode == "normal"
    assert result.to_dict()["lives_left"] == 2


def test_snapshot_lists_visible_gates():
    scene = FallScene()
    scene.on_enter(seed=1)
    gate = scene.gates.gates[0]
    scene.camera.y = gate.depth
    snap = scene.snapshot()
    assert snap["gates"] == [gate.to_dict()]


def test_passed_returns_the_deepest_gate_flown_past():
    gates = track()
    gates.ensure(3000)
    first, second = gates.gates[0], gates.gates[1]
    assert gates.passed(0) is None
    assert gates.passed(first.depth + first.height / 2) is None  # still inside the gate
    assert gates.passed(first.depth + first.height) is first
    assert gates.passed(second.depth - 1) is first
    assert gates.passed(second.depth + second.height + 1) is second
