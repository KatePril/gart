"""Player-facing texts of this package: locales/<language>.json, section "menu"."""

from src.core.i18n import TextModule

__getattr__ = TextModule("menu")
