from typing import Any

from src.campaign.state import CampaignState
from src.core import i18n
from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene
from src.menu import texts
from src.strike.config import StrikeConfig

MAIN_PAGE = "main"
ITEMS = ("continue", "new", "mode", "language", "controls", "about")


class MenuScene(Scene):
    name = "menu"

    def __init__(
        self,
        configs: ConfigLoader | None = None,
        state: CampaignState | None = None,
    ) -> None:
        super().__init__()
        self.config = StrikeConfig.from_dict((configs or ConfigLoader()).load("sectors.json"))
        self.state = state or CampaignState.new(self.config)
        self.page = MAIN_PAGE
        self.cursor = self._enabled()[0]

    def on_enter(self, **params: Any) -> None:
        self.page = MAIN_PAGE
        self.cursor = self._enabled()[0]

    def _enabled(self) -> list[str]:
        return [item for item in ITEMS if item != "continue" or self.state.has_progress]

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        if self.page == MAIN_PAGE:
            self._handle_main(pressed)
        else:
            self._handle_page(pressed)

    def _handle_main(self, pressed: set[Action]) -> None:
        if Action.UP in pressed:
            self._move(-1)
        if Action.DOWN in pressed:
            self._move(1)
        if Action.CONFIRM in pressed:
            self._choose(self.cursor)

    def _handle_page(self, pressed: set[Action]) -> None:
        if self.page == "confirm_new" and Action.CONFIRM in pressed:
            self._start_new()
        elif pressed & {Action.CONFIRM, Action.PAUSE}:
            self.page = MAIN_PAGE

    def _move(self, step: int) -> None:
        items = self._enabled()
        self.cursor = items[(items.index(self.cursor) + step) % len(items)]

    def _choose(self, item: str) -> None:
        if item == "continue":
            self._open_hub()
        elif item == "new":
            self._ask_new()
        elif item == "mode":
            self.state.next_mode(self.config)
        elif item == "language":
            i18n.next_language()
        else:
            self.page = item

    def _ask_new(self) -> None:
        if self.state.has_progress:
            self.page = "confirm_new"
        else:
            self._start_new()

    def _start_new(self) -> None:
        self.state.restart(self.config)
        self._open_hub()

    def _open_hub(self) -> None:
        if self.manager is not None:
            self.manager.switch("hub")

    def _label(self, item: str) -> str:
        label = texts.ITEM_LABELS[item]
        if item == "mode":
            return f"{label}: {self.config.modes[self.state.mode].label}"
        if item == "language":
            return f"{label}: {texts.LANGUAGE_NAMES[i18n.language()]}"
        return label

    def _hint(self) -> str:
        if self.page == MAIN_PAGE:
            return texts.HINT_MAIN
        if self.page == "confirm_new":
            return texts.HINT_CONFIRM_NEW
        return texts.HINT_BACK

    def snapshot(self) -> dict[str, Any]:
        enabled = self._enabled()
        return {
            "title": texts.TITLE,
            "page": self.page,
            "items": [
                {"id": item, "label": self._label(item), "enabled": item in enabled}
                for item in ITEMS
            ],
            "cursor": self.cursor,
            "lines": list(texts.PAGE_LINES.get(self.page, ())),
            "hint": self._hint(),
        }
