"""Player-facing text in every supported language, backed by python-i18n.

Translations live in `locales/<language>.json`. A key missing in the current language
falls back to the default one, and a key missing everywhere is shown as is.
"""

from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any

import i18n
from i18n import resource_loader, translations

LOCALES_DIR = Path(__file__).resolve().parents[2] / "locales"
LANGUAGES = ("uk", "en")
DEFAULT_LANGUAGE = "uk"

Text = str | tuple[str, ...] | MappingProxyType


def _setup() -> None:
    i18n.set("file_format", "json")
    i18n.set("filename_format", "{locale}.{format}")
    i18n.set("skip_locale_root_data", True)
    i18n.set("fallback", DEFAULT_LANGUAGE)
    i18n.load_path.append(str(LOCALES_DIR))
    for code in LANGUAGES:
        resource_loader.load_directory(str(LOCALES_DIR), code)
    i18n.set("locale", DEFAULT_LANGUAGE)


def language() -> str:
    return i18n.get("locale")


def set_language(code: str) -> None:
    if code not in LANGUAGES:
        raise ValueError(f"unknown language {code!r}")
    i18n.set("locale", code)


def next_language() -> str:
    """Switches to the next supported language and returns it."""
    index = LANGUAGES.index(language())
    set_language(LANGUAGES[(index + 1) % len(LANGUAGES)])
    return language()


def _has(key: str) -> bool:
    return translations.has(key, language()) or translations.has(key, DEFAULT_LANGUAGE)


def _keys() -> list[str]:
    return list(translations.container.get(DEFAULT_LANGUAGE, {}))


def _leaf(key: str) -> str | tuple[str, ...]:
    for code in (language(), DEFAULT_LANGUAGE):
        value = translations.get(key, locale=code)
        if isinstance(value, list):
            return tuple(value)
        if value is not None:
            return i18n.t(key)
    return key


def _children(prefix: str) -> list[str]:
    start = f"{prefix}."
    names = [key[len(start) :].split(".")[0] for key in _keys() if key.startswith(start)]
    return list(dict.fromkeys(names))


def group(prefix: str) -> MappingProxyType:
    """All texts under `prefix` as a read-only mapping (nested groups included)."""
    return MappingProxyType({name: text(f"{prefix}.{name}") for name in _children(prefix)})


def text(key: str) -> Text:
    """A string, a tuple of lines or a group of texts, in the current language."""
    return _cached_text(language(), key)


@cache
def _cached_text(code: str, key: str) -> Text:
    """Translations never change after loading, so each key is resolved once per language."""
    if _has(key):
        return _leaf(key)
    if _children(key):
        return group(key)
    return key


class TextModule:
    """Serves a module's text constants lazily, so they follow the current language.

    A constant `NAME` of namespace `ns` is the text at key `ns.name`.
    """

    def __init__(self, namespace: str) -> None:
        self.namespace = namespace

    def __call__(self, name: str) -> Any:
        key = f"{self.namespace}.{name.lower()}"
        value = text(key) if name.isupper() else key
        if value == key:
            raise AttributeError(f"no text {name!r} in {self.namespace!r}")
        return value


_setup()
