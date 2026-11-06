from collections.abc import Mapping
from typing import Any

from src.strike import texts
from src.strike.map import TacticalMap


def _number(value: float) -> str:
    return f"{round(value, 1):g}"


def _name(sector_id: str, tactical_map: TacticalMap, labels: Mapping[str, str]) -> str:
    sector = tactical_map.sector(sector_id)
    return f"{sector_id} {labels.get(sector.type, sector.type)}"


def _effect(event: Mapping[str, Any], tactical_map: TacticalMap, labels: Mapping[str, str]) -> str:
    template = texts.TRAIT_EFFECTS.get(event["event"], texts.TRAIT_EFFECTS["destroyed"])
    unpowered = ", ".join(_name(i, tactical_map, labels) for i in event.get("unpowered", [])) or "-"
    return template.format(damage=_number(event.get("damage", 0.0)), unpowered=unpowered)


def _destroyed_lines(
    report: Mapping[str, Any], tactical_map: TacticalMap, labels: Mapping[str, str]
) -> list[str]:
    events = {event["id"]: event for event in report["traits"]}
    if not report["destroyed"]:
        return [texts.REPORT_NO_DESTROYED]
    return [
        texts.REPORT_DESTROYED.format(
            sector=_name(sector_id, tactical_map, labels),
            effect=_effect(events.get(sector_id, {"event": "destroyed"}), tactical_map, labels),
        )
        for sector_id in report["destroyed"]
    ]


def report_lines(
    report: Mapping[str, Any], tactical_map: TacticalMap, labels: Mapping[str, str]
) -> list[str]:
    destruction = texts.REPORT_DESTRUCTION.format(
        before=_number(report["destruction_before"]), after=_number(report["destruction_after"])
    )
    if report["target_id"] is None:
        return [texts.REPORT_NO_TARGETS, destruction]
    lines = [
        texts.REPORT_TARGET.format(target=_name(report["target_id"], tactical_map, labels)),
        texts.REPORT_IMPACT.format(impact=_name(report["impact_id"], tactical_map, labels)),
    ]
    chance = round(report["chance"] * 100)
    if report["intercepted"]:
        return [*lines, texts.REPORT_INTERCEPTED.format(chance=chance), destruction]
    if report["direct_damage"] == 0:
        damage_line = texts.REPORT_IMPACT_WASTED
    else:
        damage_line = texts.REPORT_DAMAGE.format(damage=_number(report["direct_damage"]))
    return [
        *lines,
        texts.REPORT_NOT_INTERCEPTED.format(chance=chance),
        damage_line,
        *_destroyed_lines(report, tactical_map, labels),
        destruction,
    ]
