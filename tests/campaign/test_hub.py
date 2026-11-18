import json
import random

import pytest

from src.campaign.scene import SEED_LIMIT, HubScene
from src.campaign.state import CampaignState
from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene, SceneManager
from src.fall.scene import FallScene
from src.strike.config import StrikeConfig


class MenuStub(Scene):
    name = "menu"


def build(state=None, seed=7):
    configs = ConfigLoader()
    hub = HubScene(configs=configs, state=state, rng=random.Random(seed))
    manager = SceneManager()
    manager.register(MenuStub())
    manager.register(hub)
    manager.register(FallScene(configs))
    manager.switch("hub")
    return manager, hub


def press(manager, *actions, axis=0):
    manager.handle_input(set(actions), axis)


def test_default_construction_gives_fresh_campaign():
    hub = HubScene()
    assert hub.state.stats.attempts == 0
    assert len(hub.state.tactical_map.sectors) == 30


def test_confirm_launches_fall_with_campaign_parameters():
    manager, hub = build(seed=7)
    press(manager, Action.CONFIRM)
    fall = manager.current
    assert isinstance(fall, FallScene)
    assert hub.state.stats.attempts == 1
    assert (fall.tier_max, fall.max_lives, fall.mod_unlocked) == (2, 3, False)
    assert fall.seed == random.Random(7).randrange(SEED_LIMIT)
    assert (fall.xp_multiplier, fall.mode) == (1.0, "normal")


def test_each_launch_draws_next_seed_from_rng():
    manager, hub = build(seed=11)
    reference = random.Random(11)
    seeds = []
    for _ in range(3):
        manager.switch("hub")
        press(manager, Action.CONFIRM)
        seeds.append(manager.current.seed)
    assert seeds == [reference.randrange(SEED_LIMIT) for _ in range(3)]
    assert hub.state.stats.attempts == 3


def test_tier_max_flows_into_fall():
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    state = CampaignState.new(config)
    state.tier_max = 4
    state.max_lives = 5
    state.mod_unlocked = True
    manager, _ = build(state=state)
    press(manager, Action.CONFIRM)
    fall = manager.current
    assert (fall.tier_max, fall.max_lives, fall.mod_unlocked) == (4, 5, True)


def test_complete_campaign_returns_to_menu_without_attempt():
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    state = CampaignState.new(config)
    for sector in state.tactical_map.sectors:
        sector.destroyed = True
        sector.hp = 0
    manager, hub = build(state=state)
    assert manager.snapshot()["complete"] is True
    press(manager, Action.CONFIRM)
    assert manager.current.name == "menu"
    assert hub.state.stats.attempts == 0


def test_last_sector_destroyed_blocks_launch():
    manager, hub = build()
    sectors = hub.state.tactical_map.sectors
    for sector in sectors[:-1]:
        sector.destroyed = True
    assert manager.snapshot()["complete"] is False
    sectors[-1].destroyed = True
    assert manager.snapshot()["complete"] is True
    press(manager, Action.CONFIRM)
    assert manager.current.name == "menu"


@pytest.mark.parametrize(
    "actions", [{Action.LEFT}, {Action.RIGHT}, {Action.MOD}, {Action.TELEMETRY}]
)
def test_other_actions_are_ignored(actions):
    manager, hub = build()
    before = hub.state.to_dict()
    manager.handle_input(actions, 0)
    assert manager.current is hub
    assert hub.state.to_dict() == before


@pytest.mark.parametrize("axis", [-1, 0, 1])
def test_held_axis_is_ignored(axis):
    manager, hub = build()
    before = hub.state.to_dict()
    manager.handle_input(set(), axis)
    manager.update(1 / 60)
    assert manager.current is hub
    assert hub.state.to_dict() == before


def test_empty_press_does_nothing():
    manager, hub = build()
    press(manager)
    assert manager.current is hub
    assert hub.state.stats.attempts == 0


def test_single_confirm_advances_one_scene():
    manager, _ = build()
    press(manager, Action.CONFIRM)
    assert manager.current.name == "fall"


def test_snapshot_contents():
    manager, _ = build()
    snap = manager.snapshot()
    assert snap["scene"] == "hub"
    assert set(snap) == {
        "scene",
        "campaign",
        "complete",
        "grid",
        "labels",
        "mode_label",
        "lives",
        "captions",
        "hint",
    }
    json.dumps(snap)
    assert snap["grid"] == {"cols": 6, "rows": 5}
    assert snap["complete"] is False
    assert snap["labels"]["fuel_depot"] == "Склад ПММ"
    assert set(snap["labels"]) == {
        "air_defense", "fuel_depot", "generator", "bunker", "command_center"
    }
    assert snap["captions"]
    assert all(isinstance(v, str) and v for v in snap["captions"].values())
    assert isinstance(snap["hint"], str) and snap["hint"]
    assert "captions" not in snap["campaign"]


def test_hint_changes_when_complete():
    manager, hub = build()
    launch_hint = manager.snapshot()["hint"]
    for sector in hub.state.tactical_map.sectors:
        sector.destroyed = True
    assert manager.snapshot()["hint"] != launch_hint


def test_snapshot_does_not_leak_caption_mutation():
    manager, hub = build()
    manager.snapshot()["captions"]["destruction"] = "x"
    assert hub.snapshot()["captions"]["destruction"] != "x"


@pytest.mark.parametrize("complete", [False, True])
def test_escape_returns_to_menu_without_attempt(complete):
    manager, hub = build()
    for sector in hub.state.tactical_map.sectors:
        sector.destroyed = complete
    press(manager, Action.PAUSE)
    assert manager.current.name == "menu"
    assert hub.state.stats.attempts == 0


def test_escape_wins_over_confirm_in_the_same_tick():
    manager, hub = build()
    press(manager, Action.PAUSE, Action.CONFIRM)
    assert manager.current.name == "menu"
    assert hub.state.stats.attempts == 0
