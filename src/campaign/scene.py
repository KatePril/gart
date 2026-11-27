import random
from typing import Any

from src.campaign import texts
from src.campaign.state import CampaignState
from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene, SceneManager
from src.narrative.journal import load_journal
from src.strike.config import StrikeConfig

SEED_LIMIT = 2**31


class HubScene(Scene):
    name = "hub"

    def __init__(
        self,
        configs: ConfigLoader | None = None,
        state: CampaignState | None = None,
        rng: random.Random | None = None,
    ) -> None:
        super().__init__()
        self.configs = configs or ConfigLoader()
        self.config = StrikeConfig.from_dict(self.configs.load("sectors.json"))
        self.state = state or CampaignState.new(self.config)
        self.rng = rng or random.Random()
        self.journal = load_journal(self.configs, self.config)

    def on_enter(self, **params: Any) -> None:
        if self._journal_due():
            self.manager.switch("journal")

    def _journal_due(self) -> bool:
        has_scene = self.manager is not None and self.manager.has("journal")
        return has_scene and bool(self.journal.pending(self.state))

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        if self.manager is None:
            return
        if Action.PAUSE in pressed:
            self.manager.switch("menu")
        elif Action.CONFIRM in pressed:
            self._confirm(self.manager)

    def _confirm(self, manager: SceneManager) -> None:
        if self.state.complete:
            manager.switch("menu")
        else:
            self._launch(manager)

    def _launch(self, manager: SceneManager) -> None:
        self.state.record_launch()
        params = self.state.fall_params(self.config)
        manager.switch("fall", seed=self.rng.randrange(SEED_LIMIT), **params)

    def snapshot(self) -> dict[str, Any]:
        complete = self.state.complete
        return {
            "campaign": self.state.to_dict(),
            "complete": complete,
            "grid": {"cols": self.state.tactical_map.cols, "rows": self.state.tactical_map.rows},
            "labels": {name: kind.label for name, kind in self.config.types.items()},
            "mode_label": self.config.modes[self.state.mode].label,
            "lives": self.state.fall_params(self.config)["max_lives"],
            "captions": dict(texts.HUB_CAPTIONS),
            "hint": texts.HUB_HINT_COMPLETE if complete else texts.HUB_HINT_LAUNCH,
        }
