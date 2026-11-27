import json

import pytest

from src.core import i18n
from src.core.i18n import LOCALES_DIR
from src.fall import texts as fall_texts
from src.strike import texts as strike_texts


def flat_keys(data, prefix=""):
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            yield from flat_keys(value, f"{path}.")
        else:
            yield path


def locale(code):
    return json.loads((LOCALES_DIR / f"{code}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("code", [code for code in i18n.LANGUAGES if code != "uk"])
def test_every_language_has_every_key(code):
    assert set(flat_keys(locale(code))) == set(flat_keys(locale("uk")))


def test_strings_follow_the_current_language():
    assert fall_texts.GATE_TITLE == "Ворота пуску"
    i18n.set_language("en")
    assert fall_texts.GATE_TITLE == "Launch gate"


def test_groups_and_lists_follow_the_current_language():
    i18n.set_language("en")
    assert strike_texts.STRIKE_CAPTIONS["fire"] == "FIRE"
    assert strike_texts.FORECAST_LEGEND[0].startswith("% on a sector")


def test_next_language_cycles_through_all_languages():
    seen = [i18n.next_language() for _ in i18n.LANGUAGES]
    assert sorted(seen) == sorted(i18n.LANGUAGES)
    assert i18n.language() == i18n.DEFAULT_LANGUAGE


def test_unknown_language_is_rejected():
    with pytest.raises(ValueError):
        i18n.set_language("xx")


def test_unknown_text_constant_raises_attribute_error():
    with pytest.raises(AttributeError):
        _ = fall_texts.NO_SUCH_TEXT


def test_missing_key_is_shown_as_is():
    assert i18n.text("no.such.key") == "no.such.key"
