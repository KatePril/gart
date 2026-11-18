from typing import Any

from src.campaign.state import CampaignState, CampaignStateError
from src.strike.config import StrikeConfig


def restore(data: Any, config: StrikeConfig) -> CampaignState | None:
    """Rebuilds a saved campaign, or None when the save is missing or invalid."""
    if data is None:
        return None
    try:
        return CampaignState.from_dict(data, config)
    except CampaignStateError:
        return None


class SaveTracker:
    """Hands out the campaign data only when it differs from the last saved copy."""

    def __init__(self) -> None:
        self.ready = False  # nothing is saved until the client has sent its save
        self._last: dict[str, Any] | None = None

    def start(self, saved: CampaignState | None) -> None:
        self.ready = True
        self._last = saved.to_dict() if saved else None

    def changes(self, state: CampaignState) -> dict[str, Any] | None:
        if not self.ready:
            return None
        data = state.to_dict()
        if data == self._last:
            return None
        self._last = data
        return data
