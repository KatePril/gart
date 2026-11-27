from typing import Any

from src.campaign.state import CampaignState, CampaignStats
from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene
from src.narrative import texts
from src.narrative.journal import FINAL, Journal, load_journal
from src.strike.config import MilestoneConfig, StrikeConfig

NEXT_SCENE = "hub"


def reward_lines(milestone: MilestoneConfig) -> list[str]:
    lines = []
    if milestone.tier_max:
        lines.append(texts.REWARD_TIER.format(count=milestone.tier_max))
    if milestone.max_lives:
        lines.append(texts.REWARD_LIVES.format(count=milestone.max_lives))
    if milestone.unlock_mod:
        lines.append(texts.REWARD_MOD)
    return lines


def stats_lines(stats: CampaignStats) -> list[str]:
    return [
        texts.STAT_ATTEMPTS.format(value=stats.attempts),
        texts.STAT_STRIKES.format(value=stats.strikes),
        texts.STAT_MAX_DEPTH.format(value=stats.max_depth),
        texts.STAT_STARS.format(value=stats.total_stars),
    ]


class JournalScene(Scene):
    """Shows the due operational log entries one by one, then opens the hub."""

    name = "journal"

    def __init__(
        self,
        configs: ConfigLoader | None = None,
        state: CampaignState | None = None,
    ) -> None:
        super().__init__()
        configs = configs or ConfigLoader()
        self.config = StrikeConfig.from_dict(configs.load("sectors.json"))
        self.journal: Journal = load_journal(configs, self.config)
        self.state = state or CampaignState.new(self.config)
        self.queue: list[str] = []
        self.index = 0

    def on_enter(self, **params: Any) -> None:
        self.queue = self.journal.pending(self.state)
        self.index = 0

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        if Action.CONFIRM not in pressed:
            return
        if self.index < len(self.queue):
            self.state.mark_seen(self.queue[self.index])
            self.index += 1
        if self.index >= len(self.queue) and self.manager is not None:
            self.manager.switch(NEXT_SCENE)

    def _section(self, entry_id: str) -> dict[str, Any] | None:
        if entry_id == FINAL:
            return {"title": texts.STATS_TITLE, "lines": stats_lines(self.state.stats)}
        milestone = self.journal.milestones.get(entry_id)
        rewards = reward_lines(milestone) if milestone else []
        return {"title": texts.REWARDS_TITLE, "lines": rewards} if rewards else None

    def snapshot(self) -> dict[str, Any]:
        if self.index >= len(self.queue):
            return {"entry": None, "hint": texts.HINT_DONE}
        entry_id = self.queue[self.index]
        entry = self.journal.entries[entry_id]
        last = self.index == len(self.queue) - 1
        return {
            "entry": {"id": entry.id, "title": entry.title, "lines": list(entry.lines)},
            "section": self._section(entry_id),
            "index": self.index + 1,
            "count": len(self.queue),
            "hint": texts.HINT_DONE if last else texts.HINT_NEXT,
        }
