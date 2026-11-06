from src.core.configs import ConfigLoader
from src.fall.run_result import RunResult
from src.strike import texts
from src.strike.config import StrikeConfig
from src.strike.map import TacticalMap
from src.strike.report import report_lines
from src.strike.resolution import no_strike_report, resolve_strike


class FixedRng:
    def __init__(self, value):
        self.value = value

    def random(self):
        return self.value


def setup():
    config = StrikeConfig.from_dict(ConfigLoader().load("sectors.json"))
    labels = {name: kind.label for name, kind in config.types.items()}
    return config, TacticalMap.from_config(config), labels


def run(power):
    return RunResult(
        tier=0, xp=0.0, stars=0, depth=0.0, power=power, lives_left=1, mode="normal"
    )


def lines_for(power, rng_value, target="x5y0", impact="x5y0"):
    config, tactical_map, labels = setup()
    report = resolve_strike(
        tactical_map, target, impact, run(power), config, FixedRng(rng_value)
    )
    return report, report_lines(report.to_dict(), tactical_map, labels), labels


def test_destroying_strike_names_impact_destroyed_sectors_and_percent():
    report, lines, labels = lines_for(1000.0, 0.999)
    text = "\n".join(lines)
    assert report.destroyed
    assert labels["fuel_depot"] in lines[1]
    assert "x5y0" in lines[1]
    for sector_id in report.destroyed:
        assert sector_id in text
    assert f"{round(report.destruction_after, 1):g}%" in lines[-1]
    assert len(report.destroyed) == sum(line.startswith("Знищено:") for line in lines)


def test_trait_effect_of_destroyed_sector_is_stated():
    _, lines, _ = lines_for(1000.0, 0.999)
    effect = texts.TRAIT_EFFECTS["explosion"].format(damage="600")
    assert any(effect in line for line in lines)


def test_strike_without_destruction_says_so():
    report, lines, _ = lines_for(10.0, 0.999)
    assert report.destroyed == []
    assert texts.REPORT_NO_DESTROYED in lines


def test_intercepted_strike_states_interception_and_chance():
    config, tactical_map, labels = setup()
    report = resolve_strike(tactical_map, "x2y0", "x2y0", run(1000.0), config, FixedRng(0.0))
    lines = report_lines(report.to_dict(), tactical_map, labels)
    percent = round(report.chance * 100)
    assert report.intercepted is True
    assert texts.REPORT_INTERCEPTED.format(chance=percent) in lines
    assert not any(line.startswith("Знищено") for line in lines)
    assert not any(line.startswith("Завдано") for line in lines)


def test_destroyed_impact_cell_states_wasted_direct_hit():
    config, tactical_map, labels = setup()
    impact = tactical_map.sector("x1y0")
    impact.hp, impact.destroyed = 0.0, True
    report = resolve_strike(tactical_map, "x2y0", "x1y0", run(600.0), config, FixedRng(0.999))
    lines = report_lines(report.to_dict(), tactical_map, labels)
    assert report.direct_damage == 0.0
    assert texts.REPORT_IMPACT_WASTED in lines
    assert not any(line.startswith("Завдано") for line in lines)
    assert lines[3] == texts.REPORT_IMPACT_WASTED
    assert lines[0].startswith("Ціль:") and "x2y0" in lines[0]
    assert lines[1].startswith("Влучання:") and "x1y0" in lines[1]
    assert lines[2].startswith("Снаряд прорвався")


def test_regular_strike_states_damage_and_not_wasted():
    report, lines, _ = lines_for(1000.0, 0.999)
    assert texts.REPORT_DAMAGE.format(damage="1000") in lines
    assert texts.REPORT_IMPACT_WASTED not in lines


def test_intercepted_strike_has_no_damage_and_no_wasted_line():
    _, lines, _ = lines_for(1000.0, 0.0, target="x2y0", impact="x2y0")
    assert texts.REPORT_IMPACT_WASTED not in lines
    assert not any(line.startswith("Завдано") for line in lines)


def test_all_destroyed_report_has_no_strike_line():
    config, tactical_map, labels = setup()
    report = no_strike_report(tactical_map, config)
    lines = report_lines(report.to_dict(), tactical_map, labels)
    assert lines[0] == texts.REPORT_NO_TARGETS
    assert len(lines) == 2


def test_lines_are_plain_strings():
    _, lines, _ = lines_for(1000.0, 0.999)
    assert lines and all(isinstance(line, str) for line in lines)
