from fastapi.testclient import TestClient

from src.core.scenes import SceneManager
from src.fall import texts
from src.fall.scene import FallScene
from src.main import app


def test_default_start_params():
    scene = FallScene()
    scene.on_enter()
    assert (scene.tier_max, scene.max_lives) == (2, 3)
    assert scene.mod_unlocked is False
    assert scene.xp_multiplier == 1.0


def test_custom_start_params():
    scene = FallScene()
    scene.on_enter(tier_max=4, max_lives=1, mod_unlocked=True, xp_multiplier=1.5)
    assert (scene.tier_max, scene.max_lives, scene.xp_multiplier) == (4, 1, 1.5)


def test_scene_falls_and_steers():
    manager = SceneManager()
    manager.register(FallScene())
    manager.switch("fall")
    manager.handle_input(set(), 1)
    for _ in range(60):
        manager.update(1 / 60)
    snap = manager.snapshot()
    assert snap["scene"] == "fall"
    assert snap["depth"] > 0
    assert snap["x"] > 0
    assert snap["camera_y"] > 0


def wait_for_scene(ws, scene):
    snap = {}
    for _ in range(30):
        snap = ws.receive_json()
        if snap["scene"] == scene:
            break
    return snap


def test_websocket_menu_to_hub_to_fall():
    client = TestClient(app)
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json()["scene"] == "menu"
        ws.send_json({"type": "key_down", "code": "Space"})
        assert wait_for_scene(ws, "hub")["scene"] == "hub"
        ws.send_json({"type": "key_up", "code": "Space"})
        ws.send_json({"type": "key_down", "code": "Space"})
        assert wait_for_scene(ws, "fall")["scene"] == "fall"


def test_snapshot_carries_hud_texts_and_messages():
    scene = FallScene()
    scene.on_enter(seed=1)
    snap = scene.snapshot()
    assert snap["captions"] == dict(texts.HUD_CAPTIONS)
    assert snap["message"] is None
    assert snap["checkpoint_interval"] == scene.physics_config.checkpoint_interval
    assert (snap["tier_name"], snap["next_tier_xp"]) == ("Куля", 100)
    scene._die()
    assert scene.snapshot()["message"] == texts.MSG_RESPAWN
    scene.lives = 0
    assert scene.snapshot()["message"] == texts.MSG_RUN_OVER


def test_snapshot_tilt_follows_lateral_speed():
    scene = FallScene()
    scene.on_enter(seed=1)
    assert scene.snapshot()["tilt"] == 0
    scene.body.vx = scene.physics_config.lateral_max_speed / 2
    assert scene.snapshot()["tilt"] == 0.5
    scene.body.vx = -scene.physics_config.lateral_max_speed
    assert scene.snapshot()["tilt"] == -1
