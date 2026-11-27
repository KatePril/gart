import pytest

from src.core.input import Action
from src.fall.progress import RunProgress
from src.fall.scene import RESPAWN_BELOW_GATE, FallScene

STEP = 1 / 60


def new_scene(**params):
    scene = FallScene()
    scene.on_enter(seed=1, **params)
    return scene


def first_obstacle(scene, kind="slab"):
    return next(o for o in scene.field.in_range(0, scene.shaft.bottom) if o.kind == kind)


def kill(scene):
    """Places the body inside a slab and runs one tick, so it dies."""
    scene.invulnerable = 0.0
    obstacle = first_obstacle(scene)
    scene.body.depth = obstacle.top + obstacle.h / 2
    scene.body.x = obstacle.x
    scene.update(STEP)
    assert scene.dead


def teleport(scene, depth):
    """Jumps to `depth` and ticks once, ignoring whatever obstacle or gate is there."""
    scene.invulnerable = 999.0
    scene.body.depth = depth
    scene.update(STEP)
    if scene.gate_prompt is not None:
        scene.handle_input({Action.PAUSE}, 0)  # decline the launch, keep falling
    scene.invulnerable = 0.0


def wait_for_death_delay(scene):
    for _ in range(int(scene.physics_config.death_delay / STEP) + 2):
        scene.update(STEP)


def wait_for_respawn(scene):
    """Waits out the death delay and presses Space to keep falling."""
    wait_for_death_delay(scene)
    scene.handle_input({Action.CONFIRM}, 0)


# --- lives ---


def test_starts_with_max_lives():
    assert new_scene().lives == 3
    assert new_scene(max_lives=1).lives == 1


def test_death_costs_one_life():
    scene = new_scene()
    kill(scene)
    assert scene.lives == 2
    assert scene.snapshot()["lives"] == 2


def test_net_does_not_cost_a_life():
    scene = new_scene()
    obstacle = first_obstacle(scene, "net")
    scene.body.depth = obstacle.top + obstacle.h / 2
    scene.body.x = obstacle.x
    scene.update(STEP)
    assert scene.lives == 3 and not scene.dead


def test_respawn_waits_for_death_delay():
    scene = new_scene()
    kill(scene)
    scene.update(STEP)
    assert scene.dead
    wait_for_respawn(scene)
    assert not scene.dead


def test_respawn_waits_for_space():
    scene = new_scene()
    kill(scene)
    wait_for_death_delay(scene)
    depth = scene.body.depth
    assert scene.snapshot()["awaiting_resume"]
    for _ in range(30):
        scene.update(STEP)
    assert scene.body.depth == depth
    scene.handle_input({Action.CONFIRM}, 0)
    scene.update(STEP)
    assert scene.body.depth > depth and not scene.snapshot()["awaiting_resume"]


def test_run_restart_waits_for_space():
    scene = new_scene(max_lives=1)
    kill(scene)
    wait_for_death_delay(scene)
    assert scene.lives == 1 and scene.awaiting_resume


def test_mod_is_ignored_while_waiting_for_space():
    scene = new_scene(mod_unlocked=True)
    kill(scene)
    wait_for_death_delay(scene)
    scene.invulnerable = 0.0
    scene.handle_input({Action.MOD}, 0)
    assert scene.invulnerable == 0.0


# --- tier loss ---


def load_progress(tier_max=4):
    from src.core.configs import ConfigLoader
    from src.fall.progress import ProgressConfig

    config = ProgressConfig.from_dict(ConfigLoader().load("tiers.json"))
    return RunProgress(config, tier_max)


def test_death_before_a_checkpoint_keeps_no_xp():
    scene = new_scene()
    scene.progress.xp = 350  # T2, all of it from stars
    kill(scene)
    assert (scene.progress.tier, scene.progress.xp) == (0, 0)


def test_death_from_t1_goes_to_t0():
    scene = new_scene()
    scene.progress.xp = 150
    kill(scene)
    assert scene.progress.tier == 0


def test_death_at_t0_stays_t0():
    scene = new_scene()
    scene.progress.xp = 40
    kill(scene)
    assert (scene.progress.tier, scene.progress.xp) == (0, 0)


def test_star_xp_is_lost_and_depth_xp_of_the_checkpoint_kept():
    progress = load_progress()
    progress.update_depth(500)  # 50 depth XP
    progress.add_stars(20)  # +200 star XP, T1
    progress.lose_tier(checkpoint=300)
    assert (progress.tier, progress.xp) == (0, 30)


def test_depth_xp_is_capped_one_tier_lower():
    progress = load_progress()
    progress.update_depth(8000)  # 800 depth XP, T3
    progress.lose_tier(checkpoint=8000)
    assert (progress.tier, progress.xp) == (2, 300)


def test_capped_tier_loses_one_tier_from_the_cap():
    progress = load_progress(tier_max=2)
    progress.update_depth(20000)  # far above T2 but capped at T2
    progress.lose_tier(checkpoint=20000)
    assert (progress.tier, progress.xp) == (1, 100)


def test_depth_xp_is_earned_again_below_the_checkpoint():
    progress = load_progress()
    progress.update_depth(500)
    progress.lose_tier(checkpoint=300)
    progress.update_depth(500)
    assert progress.xp == 50


# --- checkpoints ---


def gate_bottom(scene, index):
    scene.gates.ensure(scene.body.depth + 3000)
    gate = scene.gates.gates[index]
    return gate.depth + gate.height


def test_no_checkpoint_before_the_first_gate():
    scene = new_scene()
    teleport(scene, gate_bottom(scene, 0) - 10)
    assert scene.checkpoint == 0


def test_every_passed_gate_becomes_the_checkpoint():
    scene = new_scene()
    for index in range(3):
        bottom = gate_bottom(scene, index)
        teleport(scene, bottom + 5)
        assert scene.checkpoint == pytest.approx(bottom + RESPAWN_BELOW_GATE)


def test_respawn_just_below_the_last_passed_gate():
    scene = new_scene()
    bottom = gate_bottom(scene, 1)
    teleport(scene, bottom + 50)
    kill(scene)
    wait_for_respawn(scene)
    assert scene.body.depth == pytest.approx(bottom + RESPAWN_BELOW_GATE, abs=2)
    assert scene.body.x == 0
    assert scene.body.vx == 0
    assert scene.lives == 2
    assert scene.gate_prompt is None


def test_respawn_before_first_checkpoint_goes_to_start():
    scene = new_scene()
    kill(scene)
    wait_for_respawn(scene)
    assert scene.body.depth < 5
    assert scene.lives == 2


def test_checkpoint_never_moves_back():
    scene = new_scene()
    bottom = gate_bottom(scene, 0)
    teleport(scene, bottom + 20)
    kill(scene)
    wait_for_respawn(scene)
    assert scene.checkpoint == pytest.approx(bottom + RESPAWN_BELOW_GATE)


def test_respawn_clears_slow():
    scene = new_scene()
    scene.body.apply_slow(0.7, 2.0)
    kill(scene)
    wait_for_respawn(scene)
    assert scene.body.speed_factor == 1.0


def test_respawn_invulnerability_then_vulnerable_again():
    scene = new_scene()
    kill(scene)
    wait_for_respawn(scene)
    assert scene.snapshot()["invulnerable"]
    obstacle = first_obstacle(scene)
    scene.body.depth = obstacle.top + obstacle.h / 2
    scene.body.x = obstacle.x
    scene.update(STEP)
    assert not scene.dead  # protected right after respawn
    for _ in range(int(scene.physics_config.respawn_invulnerability / STEP) + 2):
        scene.update(STEP)
    assert not scene.snapshot()["invulnerable"]
    scene.body.depth = obstacle.top + obstacle.h / 2
    scene.body.x = obstacle.x
    scene.update(STEP)
    assert scene.dead


def test_stars_stay_collected_after_respawn():
    scene = new_scene()
    star = scene.stars.in_range(0, scene.shaft.bottom)[0]
    scene.body.depth = star.y - 0.01
    scene.body.x = star.x
    scene.update(STEP)
    collected = set(scene.stars.collected)
    assert collected
    kill(scene)
    wait_for_respawn(scene)
    assert scene.stars.collected >= collected


# --- last life ---


def test_last_life_lost_restarts_run_from_start():
    scene = new_scene(max_lives=1)
    teleport(scene, 2300)
    scene.progress.xp = 500
    kill(scene)
    assert scene.snapshot()["run_over"]
    wait_for_respawn(scene)
    assert not scene.dead
    assert scene.body.depth < 5
    assert scene.lives == 1
    assert scene.checkpoint == 0
    assert scene.progress.xp < 10
    assert scene.progress.stars == 0
    assert scene.stars.collected == set()


def test_losing_all_lives_one_by_one_restarts_run():
    scene = new_scene(max_lives=3)
    for expected in (2, 1):
        kill(scene)
        assert scene.lives == expected
        assert not scene.snapshot()["run_over"]
        wait_for_respawn(scene)
    kill(scene)
    assert scene.snapshot()["run_over"]
    wait_for_respawn(scene)
    assert scene.lives == 3
    assert scene.body.depth < 5


def test_last_life_death_does_not_apply_tier_loss_before_reset():
    scene = new_scene(max_lives=1)
    scene.progress.xp = 350
    kill(scene)
    assert scene.progress.xp >= 350  # no tier loss: the run restarts anyway
    wait_for_respawn(scene)
    assert scene.progress.xp < 10
