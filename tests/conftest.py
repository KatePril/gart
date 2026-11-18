import pytest

from src.narrative.journal import Journal


@pytest.fixture(autouse=True)
def skip_journal(request, monkeypatch):
    """Scene-flow tests predate the journal; only tests marked `journal` see its entries."""
    if "journal" not in request.keywords:
        monkeypatch.setattr(Journal, "pending", lambda self, state: [])
