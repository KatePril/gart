import pytest
from fastapi.testclient import TestClient

from src.campaign.save import SaveTracker, restore
from src.campaign.state import CampaignState
from src.core.configs import ConfigLoader
from src.core.session import GameSession
from src.main import app
from src.strike.config import StrikeConfig

STEP = 1 / 60


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


@pytest.fixture
def played(config) -> CampaignState:
    state = CampaignState.new(config)
    state.record_launch()
    state.record_strike(900.0, 4)
    return state


def test_restore_valid_save(played, config):
    assert restore(played.to_dict(), config) == played


@pytest.mark.parametrize("data", [None, {}, [], "save", {"destruction": 0}])
def test_restore_rejects_missing_or_broken_save(data, config):
    assert restore(data, config) is None


def test_restore_rejects_save_from_another_map(played, config):
    data = played.to_dict()
    data["sectors"][0]["type"] = "unknown_type"
    assert restore(data, config) is None


def test_tracker_is_silent_until_started(played):
    assert SaveTracker().changes(played) is None


def test_tracker_without_save_writes_current_state_once(played):
    tracker = SaveTracker()
    tracker.start(None)
    assert tracker.changes(played) == played.to_dict()
    assert tracker.changes(played) is None


def test_tracker_with_save_writes_only_changes(played):
    tracker = SaveTracker()
    tracker.start(played)
    assert tracker.changes(played) is None
    played.record_launch()
    assert tracker.changes(played)["stats"]["attempts"] == 2
    assert tracker.changes(played) is None


def test_session_sends_no_save_before_the_client_loads():
    assert "save" not in GameSession().advance(STEP)


def test_session_restores_the_client_save(played):
    session = GameSession()
    session.handle_message({"type": "load", "state": played.to_dict()})
    assert session.campaign == played
    assert session.hub.state is session.campaign
    assert session.strike.state is session.campaign
    assert "save" not in session.advance(STEP)


def test_session_ignores_broken_save_and_overwrites_it():
    session = GameSession()
    session.handle_message({"type": "load", "state": {"broken": True}})
    snapshot = session.advance(STEP)
    assert snapshot["save"] == CampaignState.new(session.config).to_dict()


def test_session_accepts_only_the_first_load(played):
    session = GameSession()
    session.handle_message({"type": "load", "state": None})
    session.handle_message({"type": "load", "state": played.to_dict()})
    assert session.campaign != played


def test_session_saves_after_a_launch():
    session = GameSession()
    session.handle_message({"type": "load", "state": None})
    session.advance(STEP)
    session.scenes.switch("hub")
    session.handle_message({"type": "key_down", "code": "Space"})
    snapshot = session.advance(STEP)
    assert snapshot["scene"] == "fall"
    assert snapshot["save"]["stats"]["attempts"] == 1


def test_websocket_round_trip_sends_save():
    with TestClient(app).websocket_connect("/ws") as socket:
        socket.send_json({"type": "load", "state": None})
        for _ in range(30):
            message = socket.receive_json()
            if "save" in message:
                break
        assert message["save"]["stats"]["attempts"] == 0
