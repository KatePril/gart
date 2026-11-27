import pytest

from src.core import i18n
from src.narrative.journal import Journal


@pytest.fixture(autouse=True)
def skip_journal(request, monkeypatch):
    """Scene-flow tests predate the journal; only tests marked `journal` see its entries."""
    if "journal" not in request.keywords:
        monkeypatch.setattr(Journal, "pending", lambda self, state: [])


@pytest.fixture(autouse=True)
def default_language():
    """The language is process wide: every test starts and ends in Ukrainian."""
    i18n.set_language(i18n.DEFAULT_LANGUAGE)
    yield
    i18n.set_language(i18n.DEFAULT_LANGUAGE)
