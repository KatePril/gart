import copy

import pytest

from src.campaign.scene import HubScene
from src.campaign.state import CampaignState, CampaignStateError
from src.core.configs import ConfigError, ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene, SceneManager
from src.core.session import GameSession
from src.narrative import texts
from src.narrative.journal import (
    BRIEFING,
    FINAL,
    FIRST_STRIKE,
    Journal,
    load_journal,
    milestone_entry_id,
)
from src.narrative.scene import JournalScene, reward_lines, stats_lines
from src.strike.config import MilestoneConfig, StrikeConfig

pytestmark = pytest.mark.journal
STEP = 1 / 60


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


@pytest.fixture(scope="module")
def raw() -> dict:
    return ConfigLoader().load("journal.json")


@pytest.fixture(scope="module")
def journal(config) -> Journal:
    return load_journal(ConfigLoader(), config)


@pytest.fixture
def state(config) -> CampaignState:
    return CampaignState.new(config)


def reach(state: CampaignState, *marks: float) -> None:
    state.milestones_reached.extend(marks)


def destroy_all(state: CampaignState) -> None:
    for sector in state.tactical_map.sectors:
        sector.hp, sector.destroyed = 0.0, True


def test_shipped_journal_has_six_entries(journal):
    assert list(journal.entries) == [
        BRIEFING,
        FIRST_STRIKE,
        "milestone_25",
        "milestone_50",
        "milestone_75",
        FINAL,
    ]
    assert all(entry.title and entry.lines for entry in journal.entries.values())


def test_milestone_entry_ids():
    assert milestone_entry_id(MilestoneConfig(at=25)) == "milestone_25"
    assert milestone_entry_id(MilestoneConfig(at=12.5)) == "milestone_12.5"
    assert milestone_entry_id(MilestoneConfig(at=100)) == FINAL


@pytest.mark.parametrize(
    ("change", "path"),
    [
        (lambda data: data.clear() or data.update({"x": []}), "x"),
        (lambda data: data.__setitem__("briefing", "text"), "briefing"),
        (lambda data: data["briefing"].__setitem__("title", 5), "briefing.title"),
        (lambda data: data["briefing"].__setitem__("lines", "text"), "briefing.lines"),
        (lambda data: data["briefing"].__setitem__("lines", [1]), "briefing.lines"),
        (lambda data: data.pop("first_strike"), "first_strike"),
        (lambda data: data.pop("milestone_50"), "milestone_50"),
        (lambda data: data.pop("final"), "final"),
    ],
)
def test_invalid_journal(raw, config, change, path):
    data = copy.deepcopy(raw)
    change(data)
    with pytest.raises(ConfigError) as error:
        Journal.from_dict(data, config)
    assert "journal.json" in str(error.value) and path in str(error.value)


def test_journal_must_be_an_object(config):
    with pytest.raises(ConfigError):
        Journal.from_dict([], config)


def test_fresh_campaign_is_due_the_briefing(journal, state):
    assert journal.pending(state) == [BRIEFING]


def test_entries_follow_campaign_events_in_order(journal, state):
    state.record_strike(900.0, 3)
    reach(state, 25, 50)
    assert journal.pending(state) == [BRIEFING, FIRST_STRIKE, "milestone_25", "milestone_50"]


def test_seen_entries_are_not_pending(journal, state):
    state.record_strike(900.0, 3)
    state.mark_seen(BRIEFING)
    state.mark_seen(BRIEFING)
    assert state.journal_seen == [BRIEFING]
    assert journal.pending(state) == [FIRST_STRIKE]


def test_final_entry_appears_once_when_complete(journal, state):
    destroy_all(state)
    reach(state, 25, 50, 75, 100)
    assert journal.due(state).count(FINAL) == 1
    assert journal.due(state)[-1] == FINAL


def test_journal_seen_round_trips(state, config):
    state.mark_seen(BRIEFING)
    assert CampaignState.from_dict(state.to_dict(), config).journal_seen == [BRIEFING]


def test_save_without_journal_loads_with_nothing_seen(state, config):
    data = state.to_dict()
    del data["journal_seen"]
    assert CampaignState.from_dict(data, config).journal_seen == []


@pytest.mark.parametrize("value", ["briefing", [1], None])
def test_invalid_journal_seen(state, config, value):
    data = state.to_dict()
    data["journal_seen"] = value
    with pytest.raises(CampaignStateError) as error:
        CampaignState.from_dict(data, config)
    assert "journal_seen" in str(error.value)


def test_reward_lines():
    milestone = MilestoneConfig(at=50, tier_max=1, max_lives=1, unlock_mod=True)
    assert reward_lines(milestone) == [
        texts.REWARD_TIER.format(count=1),
        texts.REWARD_LIVES.format(count=1),
        texts.REWARD_MOD,
    ]
    assert reward_lines(MilestoneConfig(at=100)) == []


def test_stats_lines(state):
    state.record_launch()
    state.record_strike(1234.4, 7)
    assert stats_lines(state.stats) == [
        "Спроби: 1",
        "Удари: 1",
        "Макс. глибина: 1234 м",
        "Зібрано зірок: 7",
    ]


class Probe(Scene):
    def __init__(self, name: str) -> None:
        super().__init__()
        self.name = name


def build(state):
    manager = SceneManager()
    scene = JournalScene(state=state)
    manager.register(scene)
    manager.register(Probe("hub"))
    manager.switch("journal")
    return manager, scene


def press(manager, *actions):
    manager.handle_input(set(actions), 0)


def test_scene_walks_through_entries_then_opens_hub(state):
    state.record_strike(900.0, 3)
    reach(state, 25)
    manager, scene = build(state)
    snap = scene.snapshot()
    assert (snap["entry"]["id"], snap["index"], snap["count"]) == (BRIEFING, 1, 3)
    assert (snap["section"], snap["hint"]) == (None, texts.HINT_NEXT)
    press(manager, Action.LEFT)
    assert scene.index == 0
    press(manager, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    snap = scene.snapshot()
    assert snap["entry"]["id"] == "milestone_25"
    rewards = [texts.REWARD_TIER.format(count=1)]
    assert snap["section"] == {"title": texts.REWARDS_TITLE, "lines": rewards}
    assert snap["hint"] == texts.HINT_DONE
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"
    assert state.journal_seen == [BRIEFING, FIRST_STRIKE, "milestone_25"]


def test_final_entry_shows_operation_stats(state):
    destroy_all(state)
    reach(state, 25, 50, 75, 100)
    state.journal_seen = [BRIEFING, "milestone_25", "milestone_50", "milestone_75"]
    _, scene = build(state)
    snap = scene.snapshot()
    assert snap["entry"]["id"] == FINAL
    assert snap["section"] == {"title": texts.STATS_TITLE, "lines": stats_lines(state.stats)}


def test_empty_queue_goes_straight_to_hub(state):
    state.mark_seen(BRIEFING)
    manager, scene = build(state)
    assert scene.snapshot() == {"entry": None, "hint": texts.HINT_DONE}
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"


def test_scene_without_manager_only_marks_seen(state):
    scene = JournalScene(state=state)
    scene.on_enter()
    scene.handle_input({Action.CONFIRM}, 0)
    assert state.journal_seen == [BRIEFING]


def test_hub_redirects_to_due_journal(state):
    manager = SceneManager()
    hub = HubScene(state=state)
    manager.register(hub)
    manager.register(JournalScene(state=state))
    manager.switch("hub")
    assert manager.current.name == "journal"
    press(manager, Action.CONFIRM)
    assert manager.current is hub


def test_hub_without_journal_scene_stays(state):
    manager = SceneManager()
    manager.register(HubScene(state=state))
    assert manager.switch("hub").name == "hub"


def tap_space(session):
    session.input.key_down("Space")
    snapshot = session.advance(STEP)
    session.input.key_up("Space")
    return snapshot


def test_session_shows_briefing_before_the_first_hub_visit():
    session = GameSession(seed=1)
    session.handle_message({"type": "load", "state": None})
    snapshot = tap_space(session)
    assert (snapshot["scene"], snapshot["entry"]["id"]) == ("journal", BRIEFING)
    snapshot = tap_space(session)
    assert snapshot["scene"] == "hub"
    assert snapshot["save"]["journal_seen"] == [BRIEFING]
