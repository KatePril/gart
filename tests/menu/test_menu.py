import pytest

from src.campaign.state import CampaignState
from src.core import i18n
from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene, SceneManager
from src.core.session import GameSession
from src.menu import texts
from src.menu.scene import ITEMS, MenuScene
from src.strike.config import StrikeConfig


class HubProbe(Scene):
    name = "hub"


@pytest.fixture(scope="module")
def config() -> StrikeConfig:
    return StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))


def played(config) -> CampaignState:
    state = CampaignState.new(config)
    state.record_launch()
    state.tier_max = 4
    return state


def build(state=None):
    menu = MenuScene(state=state)
    manager = SceneManager()
    manager.register(menu)
    manager.register(HubProbe())
    manager.switch("menu")
    return manager, menu


def press(manager, *actions):
    manager.handle_input(set(actions), 0)


def test_fresh_campaign_hides_continue(config):
    _, menu = build(CampaignState.new(config))
    snap = menu.snapshot()
    assert snap["title"] == texts.TITLE
    assert [item["id"] for item in snap["items"]] == list(ITEMS)
    assert snap["items"][0]["enabled"] is False
    assert snap["cursor"] == "new"
    assert snap["hint"] == texts.HINT_MAIN


def test_campaign_with_progress_starts_on_continue(config):
    manager, menu = build(played(config))
    assert menu.snapshot()["cursor"] == "continue"
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"
    assert menu.state.tier_max == 4


def test_cursor_wraps_and_skips_disabled_items(config):
    manager, menu = build(CampaignState.new(config))
    press(manager, Action.UP)
    assert menu.cursor == "about"
    press(manager, Action.DOWN)
    assert menu.cursor == "new"
    press(manager, Action.DOWN)
    assert menu.cursor == "mode"


def test_new_operation_without_progress_opens_hub_directly(config):
    manager, menu = build(CampaignState.new(config))
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"


def test_new_operation_with_progress_asks_first(config):
    manager, menu = build(played(config))
    press(manager, Action.DOWN)
    press(manager, Action.CONFIRM)
    snap = menu.snapshot()
    assert snap["page"] == "confirm_new"
    assert snap["lines"] == list(texts.PAGE_LINES["confirm_new"])
    assert snap["hint"] == texts.HINT_CONFIRM_NEW
    press(manager, Action.PAUSE)
    assert menu.page == "main"
    assert menu.state.has_progress


def test_confirmed_new_operation_resets_campaign_but_keeps_mode(config):
    state = played(config)
    state.mode = "hardcore"
    manager, menu = build(state)
    press(manager, Action.DOWN)
    press(manager, Action.CONFIRM)
    press(manager, Action.CONFIRM)
    assert manager.current.name == "hub"
    assert menu.state is state
    assert (state.has_progress, state.tier_max, state.mode) == (False, 2, "hardcore")


def test_mode_item_cycles_modes(config):
    manager, menu = build(CampaignState.new(config))
    press(manager, Action.DOWN)
    assert menu.snapshot()["items"][2]["label"] == "Режим: Звичайний"
    press(manager, Action.CONFIRM)
    assert menu.state.mode == "hardcore"
    assert menu.snapshot()["items"][2]["label"] == "Режим: Хардкор"
    assert manager.current.name == "menu"


def test_language_item_switches_every_menu_text(config):
    manager, menu = build(CampaignState.new(config))
    press(manager, Action.DOWN)
    press(manager, Action.DOWN)
    assert menu.snapshot()["items"][3]["label"] == "Мова: Українська"
    press(manager, Action.CONFIRM)
    assert i18n.language() == "en"
    snap = menu.snapshot()
    assert snap["items"][3]["label"] == "Language: English"
    assert (snap["title"], snap["items"][2]["label"]) == ("Gart", "Mode: Normal")


@pytest.mark.parametrize("page", ["controls", "about"])
@pytest.mark.parametrize("back", [Action.PAUSE, Action.CONFIRM])
def test_info_pages_open_and_close(config, page, back):
    manager, menu = build(CampaignState.new(config))
    menu.cursor = page
    press(manager, Action.CONFIRM)
    snap = menu.snapshot()
    assert (snap["page"], snap["hint"]) == (page, texts.HINT_BACK)
    assert snap["lines"] == list(texts.PAGE_LINES[page])
    press(manager, back)
    assert menu.page == "main"


def test_reentering_menu_resets_page_and_cursor(config):
    manager, menu = build(played(config))
    menu.page, menu.cursor = "about", "about"
    manager.switch("menu")
    assert (menu.page, menu.cursor) == ("main", "continue")


def test_menu_without_manager_does_not_crash(config):
    menu = MenuScene(state=CampaignState.new(config))
    menu.handle_input({Action.CONFIRM}, 0)
    assert menu.page == "main"


def test_session_menu_shares_the_loaded_campaign(config):
    session = GameSession()
    session.handle_message({"type": "load", "state": played(config).to_dict()})
    session.advance(1 / 60)
    menu = session.scenes.current
    assert menu.state is session.campaign
    assert menu.snapshot()["items"][0]["enabled"] is True


def test_loaded_save_moves_the_menu_cursor_to_continue(config):
    session = GameSession()
    assert session.advance(1 / 60)["cursor"] == "new"
    session.handle_message({"type": "load", "state": played(config).to_dict()})
    assert session.advance(1 / 60)["cursor"] == "continue"
