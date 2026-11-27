import pytest

from src.core.input import Action
from src.fall.mod import InvulnerabilityMod, ModConfig
from src.fall.scene import FallScene

STEP = 1 / 60


def test_config_reads_known_fields_only():
    config = ModConfig.from_dict({"duration": 2.0, "cooldown": 10.0, "extra": 1})
    assert config == ModConfig(duration=2.0, cooldown=10.0)


def test_locked_mod_never_activates():
    mod = InvulnerabilityMod(ModConfig(), unlocked=False)
    assert mod.activate() == 0.0
    assert mod.snapshot() == {"unlocked": False, "ready": False, "cooldown": 0.0}


def test_mod_activates_then_recharges():
    mod = InvulnerabilityMod(ModConfig(duration=3.0, cooldown=30.0), unlocked=True)
    assert mod.activate() == 3.0
    assert mod.activate() == 0.0
    mod.update(29.0)
    assert not mod.ready
    assert mod.snapshot()["cooldown"] == pytest.approx(1.0)
    mod.update(1.0)
    assert mod.ready
    assert mod.activate() == 3.0


def fall(unlocked: bool) -> FallScene:
    scene = FallScene()
    scene.on_enter(mod_unlocked=unlocked, seed=1)
    return scene


def test_shipped_mod_values():
    assert fall(True).mod_config == ModConfig(duration=3.0, cooldown=30.0)


def test_e_grants_invulnerability_in_the_fall():
    scene = fall(True)
    scene.handle_input({Action.MOD}, 0)
    assert scene.invulnerable == 3.0
    assert scene.snapshot()["invulnerable"] is True
    assert scene.snapshot()["mod"]["ready"] is False


def test_e_does_nothing_while_locked():
    scene = fall(False)
    scene.handle_input({Action.MOD}, 0)
    assert scene.invulnerable == 0.0
    assert scene.snapshot()["mod"]["unlocked"] is False


def test_e_does_nothing_while_dead():
    scene = fall(True)
    scene.dead = True
    scene.handle_input({Action.MOD}, 0)
    assert scene.invulnerable == 0.0
    assert scene.mod.ready


def test_mod_does_not_shorten_longer_invulnerability():
    scene = fall(True)
    scene.invulnerable = 5.0
    scene.handle_input({Action.MOD}, 0)
    assert scene.invulnerable == 5.0


def test_invulnerability_runs_out_and_cooldown_ticks_during_the_fall():
    scene = fall(True)
    scene.handle_input({Action.MOD}, 0)
    for _ in range(int(3.5 / STEP)):
        scene.update(STEP)
    assert scene.invulnerable == 0.0
    assert scene.mod.cooldown_left == pytest.approx(26.5, abs=0.1)


def test_mod_survives_respawn_but_resets_with_the_run():
    scene = fall(True)
    scene.handle_input({Action.MOD}, 0)
    scene._respawn()
    assert not scene.mod.ready
    scene._reset()
    assert scene.mod.ready
