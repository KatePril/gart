import math
import random
from dataclasses import asdict, replace
from enum import StrEnum
from typing import Any

from src.campaign.state import CampaignState
from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene
from src.fall.run_result import RunResult
from src.strike import interception, resolution, texts
from src.strike.aim import Bounds, accuracy, aim_bounds, crater_radius, impact_point, place_mark
from src.strike.aiming import Slider
from src.strike.config import MilestoneConfig, StrikeConfig
from src.strike.flight import edge_point
from src.strike.forecast import forecast
from src.strike.insight import insight
from src.strike.map import Sector
from src.strike.regions import Point, Region, region_at, regions_for
from src.strike.report import report_lines
from src.strike.resolution import StrikeReport

RUN_RESULT_KEYS = ("tier", "xp", "stars", "depth", "power", "lives_left", "mode")


class RunResultError(ValueError):
    pass


class Phase(StrEnum):
    SELECT = "select"
    AIM_X = "aim_x"
    AIM_Y = "aim_y"
    REPORT = "report"


def parse_run_result(raw: Any) -> RunResult:
    if raw is None:
        raise RunResultError("run_result: missing")
    if not isinstance(raw, dict):
        raise RunResultError("run_result: must be a dict")
    for key in RUN_RESULT_KEYS:
        if key not in raw:
            raise RunResultError(f"run_result: missing key '{key}'")
    for key in ("tier", "stars", "lives_left"):
        value = raw[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise RunResultError(f"run_result: '{key}' must be a non-negative int")
    for key in ("xp", "depth", "power"):
        value = raw[key]
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
            raise RunResultError(f"run_result: '{key}' must be a non-negative finite number")
    if not isinstance(raw["mode"], str):
        raise RunResultError("run_result: 'mode' must be a str")
    return RunResult(**{key: raw[key] for key in RUN_RESULT_KEYS})


class StrikeScene(Scene):
    name = "strike"

    def __init__(
        self,
        configs: ConfigLoader | None = None,
        state: CampaignState | None = None,
        rng: random.Random | None = None,
        mark_rng: random.Random | None = None,
    ) -> None:
        super().__init__()
        self.rng = rng or random.Random()  # interception rolls
        self.mark_rng = mark_rng or random.Random()  # where the aim mark appears
        self.configs = configs or ConfigLoader()
        self.config = StrikeConfig.from_dict(self.configs.load("sectors.json"))
        self.state = state or CampaignState.new(self.config)
        self._reset()

    def _reset(self) -> None:
        self.run_result: RunResult | None = None
        self.phase = Phase.SELECT
        self.cursor_id: str | None = None
        self.target_id: str | None = None
        self.report: StrikeReport | None = None
        self.new_milestones: list[MilestoneConfig] = []
        self.slider_x = Slider()
        self.slider_y = Slider()
        self.mark: Point | None = None
        self.accuracy: float | None = None
        self.impact: Point | None = None
        self.flight: dict[str, Any] = {}

    def _region(self, sector_id: str) -> Region:
        return regions_for(self.state.tactical_map)[sector_id]

    def _bounds(self) -> Bounds:
        cols, rows = self.state.tactical_map.cols, self.state.tactical_map.rows
        window = self.config.aiming.window_cells
        return aim_bounds(self._region(self.target_id), window, cols, rows)

    def _selectable(self) -> list[Sector]:
        return [sector for sector in self.state.tactical_map.sectors if not sector.destroyed]

    def on_enter(self, **params: Any) -> None:
        run_result = parse_run_result(params.get("run_result"))
        self._reset()
        self.run_result = run_result
        selectable = self._selectable()
        if selectable:
            self.cursor_id = selectable[0].id
        else:
            self.report = resolution.no_strike_report(self.state.tactical_map, self.config)
            self.phase = Phase.REPORT

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        if self.phase is Phase.SELECT:
            self._handle_select(pressed)
        elif Action.CONFIRM in pressed:
            self._confirm()

    def _handle_select(self, pressed: set[Action]) -> None:
        if Action.LEFT in pressed:
            self._move_cursor(-1)
        if Action.RIGHT in pressed:
            self._move_cursor(1)
        if Action.CONFIRM in pressed:
            self._confirm()

    def _move_cursor(self, step: int) -> None:
        selectable = self._selectable()
        ids = [sector.id for sector in selectable]
        index = ids.index(self.cursor_id)
        self.cursor_id = ids[(index + step) % len(ids)]

    def _confirm(self) -> None:
        if self.phase is Phase.SELECT:
            self.target_id = self.cursor_id
            self.mark = place_mark(self._region(self.target_id), self.mark_rng)
            self.phase = Phase.AIM_X
        elif self.phase is Phase.AIM_X:
            self.slider_x.stop()
            self.phase = Phase.AIM_Y
        elif self.phase is Phase.AIM_Y:
            self.slider_y.stop()
            self._resolve()
        elif self.manager is not None:
            self.manager.switch("hub")

    def _resolve(self) -> None:
        regions = regions_for(self.state.tactical_map)
        self.impact = impact_point(self._bounds(), self.slider_x.p, self.slider_y.p)
        impact_id = region_at(regions, self.impact) or self.target_id
        self.accuracy = accuracy(regions[self.target_id], self.mark, self.impact)
        aimed = replace(self.run_result, power=self.run_result.power * self.accuracy)
        self.flight = self._flight_before_strike()
        self.report = resolution.resolve_strike(
            self.state.tactical_map, self.target_id, impact_id, aimed, self.config, self.rng
        )
        if not self.report.intercepted:
            self.state.add_crater(*self.impact, crater_radius(self.report.direct_damage))
        self.state.update_destruction(self.report.destruction_after)
        self.new_milestones = self.state.apply_milestones(self.config.milestones)
        self.state.record_strike(self.run_result.depth, self.run_result.stars)
        self.phase = Phase.REPORT

    def _flight_before_strike(self) -> dict[str, Any]:
        """Everything the client needs to replay the strike, taken before the map changes."""
        tactical_map = self.state.tactical_map
        target = tactical_map.sector(self.target_id)
        path = interception.safest_path(tactical_map, self.config, target)
        return {
            "origin": list(self._launch_point(path[0])),
            "impact": list(self.impact),
            "shooters": [s.id for s in interception.covering(tactical_map, self.config, target)],
            "sectors_before": [
                {"id": s.id, "hp": s.hp, "destroyed": s.destroyed} for s in tactical_map.sectors
            ],
        }

    def _launch_point(self, cell: tuple[int, int]) -> Point:
        tactical_map = self.state.tactical_map
        sector = tactical_map.at(*cell)
        if sector is not None and sector.destroyed and sector.id != self.target_id:
            return self._region(sector.id).center  # launched from a captured sector
        return edge_point(tactical_map, cell)

    def _chance_for(self, sector: Sector) -> float:
        return interception.chance(
            self.state.tactical_map, self.config, sector, self.run_result.tier
        )

    def _explained_id(self) -> str | None:
        return self.cursor_id if self.phase is Phase.SELECT else self.target_id

    def _explanation(self) -> dict[str, Any] | None:
        sector_id = self._explained_id()
        if self.run_result is None or sector_id is None or self.phase is Phase.REPORT:
            return None
        target = self.state.tactical_map.sector(sector_id)
        tier = self.run_result.tier
        return forecast(self.state.tactical_map, self.config, target, tier).to_dict()

    def _insight(self) -> dict[str, Any] | None:
        sector_id = self._explained_id()
        if self.run_result is None or sector_id is None or self.phase is Phase.REPORT:
            return None
        target = self.state.tactical_map.sector(sector_id)
        return insight(self.state.tactical_map, self.config, target, self.run_result).to_dict()

    def select(self, sector_id: str) -> None:
        """Moves the cursor to a sector picked on the map (by mouse)."""
        if self.phase is not Phase.SELECT:
            return
        if sector_id in {sector.id for sector in self._selectable()}:
            self.cursor_id = sector_id

    def _forecast(self) -> dict[str, float]:
        if self.run_result is None:
            return {}
        return {sector.id: self._chance_for(sector) for sector in self._selectable()}

    def _projectile(self) -> dict[str, Any]:
        if self.run_result is None:
            return {"tier": 0, "power": 0.0, "direct_damage": 0.0, "splash_pool": 0.0}
        return {
            "tier": self.run_result.tier,
            "power": self.run_result.power,
            "direct_damage": resolution.direct_damage(self.run_result, self.config),
            "splash_pool": resolution.splash_pool(self.run_result, self.config),
        }

    def update(self, dt: float) -> None:
        sweep_time = self.config.aiming.sweep_time
        if self.phase is Phase.AIM_X:
            self.slider_x.update(dt, sweep_time)
        elif self.phase is Phase.AIM_Y:
            self.slider_y.update(dt, sweep_time)

    def _windows(self) -> tuple[list[float] | None, list[float] | None]:
        if self.target_id is None:
            return None, None
        x_window, y_window = self._bounds()
        return list(x_window), list(y_window)

    def _aim_snapshot(self) -> dict[str, Any]:
        return {
            "mark": list(self.mark) if self.mark else None,
            "impact": list(self.impact) if self.impact else None,
            "accuracy": self.accuracy,
        }

    def _active_axis(self) -> str | None:
        if self.phase is Phase.AIM_X:
            return "x"
        if self.phase is Phase.AIM_Y:
            return "y"
        return None

    def _report_snapshot(self, labels: dict[str, str]) -> dict[str, Any] | None:
        if self.phase is not Phase.REPORT or self.report is None:
            return None
        data = self.report.to_dict()
        data["lines"] = report_lines(data, self.state.tactical_map, labels)
        data["flight"] = dict(self.flight, intercepted=self.report.intercepted)
        return data

    def snapshot(self) -> dict[str, Any]:
        x_window, y_window = self._windows()
        labels = {name: kind.label for name, kind in self.config.types.items()}
        return {
            "phase": self.phase.value,
            "run_result": self.run_result.to_dict() if self.run_result else None,
            "projectile": self._projectile(),
            "campaign": self.state.to_dict(),
            "grid": {"cols": self.state.tactical_map.cols, "rows": self.state.tactical_map.rows},
            "labels": labels,
            "cursor_id": self.cursor_id if self.phase is Phase.SELECT else None,
            "target_id": self.target_id,
            "slider": {
                "x": self.slider_x.p,
                "y": self.slider_y.p,
                "window_x": x_window,
                "window_y": y_window,
                "active": self._active_axis(),
            },
            "forecast": self._forecast(),
            "aim": self._aim_snapshot(),
            "explanation": self._explanation(),
            "insight": self._insight(),
            "legend": list(texts.FORECAST_LEGEND),
            "report": self._report_snapshot(labels),
            "milestones": [asdict(milestone) for milestone in self.new_milestones],
            "captions": dict(texts.STRIKE_CAPTIONS),
            "hint": texts.HINTS[self.phase.value],
        }
