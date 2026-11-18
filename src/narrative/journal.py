from dataclasses import dataclass
from typing import Any

from src.campaign.state import CampaignState
from src.core.configs import ConfigError, ConfigLoader
from src.strike.config import MilestoneConfig, StrikeConfig

_FILE = "journal.json"
BRIEFING = "briefing"
FIRST_STRIKE = "first_strike"
FINAL = "final"


@dataclass(frozen=True)
class JournalEntry:
    id: str
    title: str
    lines: tuple[str, ...]


def milestone_entry_id(milestone: MilestoneConfig) -> str:
    return FINAL if milestone.at >= 100 else f"milestone_{milestone.at:g}"


def _fail(path: str, message: str) -> ConfigError:
    return ConfigError(f"{_FILE}: {path} {message}")


def _parse_entry(entry_id: str, block: Any) -> JournalEntry:
    if not isinstance(block, dict):
        raise _fail(entry_id, "must be an object")
    title, lines = block.get("title"), block.get("lines")
    if not isinstance(title, str):
        raise _fail(f"{entry_id}.title", "must be a string")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise _fail(f"{entry_id}.lines", "must be a list of strings")
    return JournalEntry(entry_id, title, tuple(lines))


class Journal:
    """Operational log entries and the rule for which of them are due."""

    def __init__(self, entries: dict[str, JournalEntry], config: StrikeConfig) -> None:
        self.entries = entries
        self.milestones = {milestone_entry_id(m): m for m in config.milestones}

    @classmethod
    def from_dict(cls, data: Any, config: StrikeConfig) -> "Journal":
        if not isinstance(data, dict):
            raise _fail("journal", "must be an object")
        journal = cls({key: _parse_entry(key, block) for key, block in data.items()}, config)
        for entry_id in (BRIEFING, FIRST_STRIKE, FINAL, *journal.milestones):
            if entry_id not in journal.entries:
                raise _fail(entry_id, "is missing")
        return journal

    def due(self, state: CampaignState) -> list[str]:
        entries = [BRIEFING]
        if state.stats.strikes > 0:
            entries.append(FIRST_STRIKE)
        reached = state.milestones_reached
        entries += [entry_id for entry_id, m in self.milestones.items() if m.at in reached]
        if state.complete:
            entries.append(FINAL)
        return list(dict.fromkeys(entries))

    def pending(self, state: CampaignState) -> list[str]:
        return [entry_id for entry_id in self.due(state) if entry_id not in state.journal_seen]


def load_journal(configs: ConfigLoader, config: StrikeConfig) -> Journal:
    return Journal.from_dict(configs.load(_FILE), config)
