import random

import pytest

from src.campaign.scene import HubScene
from src.campaign.state import CampaignState
from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene, SceneManager
from src.fall.run_result import RunResult
from src.strike.config import StrikeConfig
from src.strike.resolution import resolve_strike


class MenuStub(Scene):
    name = "menu"


class FallStub(Scene):
    name = "fall"


class FixedRng:
    def random(self):
        return 0.999


def run(power, tier=0):
    return RunResult(
        tier=tier, xp=0.0, stars=0, depth=0.0, power=power, lives_left=1, mode="normal"
    )


@pytest.fixture(scope="module")
def config():
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


def test_two_hundred_seeded_strikes_keep_destruction_monotonic_and_in_range(config):
    state = CampaignState.new(config)
    tactical_map = state.tactical_map
    picker = random.Random(99)
    rng = random.Random(5)
    previous = state.destruction
    for _ in range(200):
        target = picker.choice(tactical_map.sectors)
        impact = picker.choice([target, *tactical_map.neighbors(target)])
        report = resolve_strike(
            tactical_map,
            target.id,
            impact.id,
            run(picker.choice([100.0, 600.0, 1500.0, 4000.0]), picker.randint(0, 4)),
            config,
            rng,
        )
        state.update_destruction(report.destruction_after)
        assert 0.0 <= state.destruction <= 100.0
        assert state.destruction >= previous
        assert report.destruction_after >= report.destruction_before
        previous = state.destruction
    assert state.destruction > 0.0


def test_destroying_last_sector_gives_hundred_percent_and_complete(config):
    state = CampaignState.new(config)
    for sector in state.tactical_map.sectors:
        if sector.type != "command_center":
            sector.hp, sector.destroyed = 0.0, True
    assert not state.complete
    command = next(s for s in state.tactical_map.sectors if s.type == "command_center")
    report = resolve_strike(
        state.tactical_map, command.id, command.id, run(100000.0), config, FixedRng()
    )
    state.update_destruction(report.destruction_after)
    assert report.destruction_after == 100.0
    assert state.destruction == 100.0
    assert state.complete is True


def test_hub_confirm_on_complete_campaign_returns_to_menu_without_attempt(config):
    state = CampaignState.new(config)
    for sector in state.tactical_map.sectors:
        sector.hp, sector.destroyed = 0.0, True
    state.update_destruction(100.0)
    hub = HubScene(state=state, rng=random.Random(1))
    manager = SceneManager()
    for scene in (MenuStub(), FallStub(), hub):
        manager.register(scene)
    manager.switch("hub")
    manager.handle_input({Action.CONFIRM}, 0)
    assert manager.current.name == "menu"
    assert state.stats.attempts == 0
