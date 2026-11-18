"""Campaign balance simulator: how many strikes a player needs to reach 100% destruction.

The fall phase is modelled from the real configs (gates, passive XP, stars, tiers);
the strike phase reuses the real game code (interception, aiming, resolution, milestones).

    python -m tools.balance --campaigns 1000
"""

import argparse
import random
import statistics
from dataclasses import dataclass, replace

from src.campaign.state import CampaignState
from src.core.configs import ConfigLoader
from src.fall.gates import GateConfig
from src.fall.progress import ProgressConfig, RunProgress
from src.fall.run_result import RunResult
from src.strike import interception
from src.strike.aim import accuracy, aim_bounds, impact_point, place_mark
from src.strike.config import StrikeConfig
from src.strike.map import Sector
from src.strike.regions import region_at, regions_for
from src.strike.resolution import resolve_strike

STEP_METERS = 10.0  # resolution of the fall model
MAX_ATTEMPTS = 1000  # safety stop for a campaign that never finishes


@dataclass(frozen=True)
class Player:
    """How the simulated player behaves; defaults describe an average player."""

    # Depth the player wants to reach before taking the next gate, as (depth, weight) pairs.
    target_depths: tuple[tuple[float, float], ...] = ((1150, 0.5), (2300, 0.35), (3450, 0.15))
    depth_spread: float = 350.0  # +- meters around the chosen target depth
    star_rate: float = 0.3  # share of stars on the path that get collected
    death_per_km: float = 0.6  # expected deaths per 1000 m of fall
    aim_spread: float = 0.2  # spread of slider stops around the window center
    mode: str = "normal"


@dataclass(frozen=True)
class Game:
    strike: StrikeConfig
    progress: ProgressConfig
    gates: GateConfig
    stars_per_meter: float

    def with_hp_scale(self, scale: float) -> "Game":
        """Same game with every sector's HP multiplied by `scale`."""
        types = {
            name: replace(kind, hp=kind.hp * scale)
            for name, kind in self.strike.types.items()
        }
        return replace(self, strike=replace(self.strike, types=types))

    @classmethod
    def load(cls, configs: ConfigLoader | None = None) -> "Game":
        configs = configs or ConfigLoader()
        return cls(
            strike=StrikeConfig.from_dict(configs.load("sectors.json")),
            progress=ProgressConfig.from_dict(configs.load("tiers.json")),
            gates=GateConfig.from_dict(configs.load("gates.json")),
            stars_per_meter=_stars_per_meter(configs.load_dir("sections")),
        )


@dataclass(frozen=True)
class CampaignResult:
    strikes: int
    hits: int  # strikes that were not intercepted
    attempts: int  # launches, including runs lost on the last life
    complete: bool
    total_power: float


def _stars_per_meter(sections: list[dict]) -> float:
    regular = [section for section in sections if not section.get("start")]
    length = sum(section["length"] for section in regular)
    return sum(len(section.get("stars", [])) for section in regular) / length


def target_depth(rng: random.Random, player: Player) -> float:
    depths, weights = zip(*player.target_depths, strict=True)
    depth = rng.choices(depths, weights=weights)[0]
    return max(0.0, depth + rng.uniform(-player.depth_spread, player.depth_spread))


def gate_depth(rng: random.Random, game: Game, player: Player) -> float:
    """Depth of the first gate at or below the depth the player is aiming for."""
    wanted, depth = target_depth(rng, player), 0.0
    while True:
        depth += rng.uniform(game.gates.min_gap, game.gates.max_gap)
        if depth >= wanted:
            return depth


def simulate_run(rng: random.Random, game: Game, state: CampaignState, player: Player):
    """Falls to the chosen gate; returns the RunResult, or None when every life is lost."""
    params = state.fall_params(game.strike)
    progress = RunProgress(game.progress, params["tier_max"], params["xp_multiplier"])
    lives, target = params["max_lives"], gate_depth(rng, game, player)
    star_chance = game.stars_per_meter * STEP_METERS * player.star_rate
    death_chance = player.death_per_km * STEP_METERS / 1000
    depth = 0.0
    while depth < target:
        depth += STEP_METERS
        progress.update_depth(depth)
        progress.add_stars(int(rng.random() < star_chance))
        if rng.random() < death_chance:
            lives -= 1
            if lives == 0:
                return None
            progress.lose_tier()
    return RunResult(
        tier=progress.tier,
        xp=progress.xp,
        stars=progress.stars,
        depth=depth,
        power=progress.power,
        lives_left=lives,
        mode=params["mode"],
    )


def choose_target(state: CampaignState, game: Game, tier: int) -> Sector:
    """Greedy player: the most valuable sector per interception risk."""
    alive = [sector for sector in state.tactical_map.sectors if not sector.destroyed]

    def score(sector: Sector) -> float:
        chance = interception.chance(state.tactical_map, game.strike, sector, tier)
        return (1 - chance) * sector.max_hp

    return max(alive, key=score)


def aim(rng: random.Random, player: Player, wanted: float = 0.5) -> float:
    """Where the player stops a slider when trying to hit `wanted` (0..1 of its sweep)."""
    return min(1.0, max(0.0, rng.gauss(wanted, player.aim_spread)))


def _share(value: float, span: tuple[float, float]) -> float:
    low, high = span
    return (value - low) / (high - low) if high > low else 0.5


def strike(rng: random.Random, game: Game, state: CampaignState, run: RunResult, player: Player):
    target = choose_target(state, game, run.tier)
    tactical_map = state.tactical_map
    regions = regions_for(tactical_map)
    region = regions[target.id]
    mark = place_mark(region, rng)
    window = game.strike.aiming.window_cells
    bounds = aim_bounds(region, window, tactical_map.cols, tactical_map.rows)
    point = impact_point(
        bounds,
        aim(rng, player, _share(mark[0], bounds[0])),
        aim(rng, player, _share(mark[1], bounds[1])),
    )
    impact_id = region_at(regions, point) or target.id
    aimed = replace(run, power=run.power * accuracy(region, mark, point))
    report = resolve_strike(tactical_map, target.id, impact_id, aimed, game.strike, rng)
    state.update_destruction(report.destruction_after)
    state.apply_milestones(game.strike.milestones)
    state.record_strike(run.depth, run.stars)
    return report


def simulate_campaign(rng: random.Random, game: Game, player: Player) -> CampaignResult:
    state = CampaignState.new(game.strike)
    state.mode = player.mode
    hits, total_power = 0, 0.0
    while not state.complete and state.stats.attempts < MAX_ATTEMPTS:
        state.record_launch()
        run = simulate_run(rng, game, state, player)
        if run is not None:
            hits += not strike(rng, game, state, run, player).intercepted
            total_power += run.power
    stats = state.stats
    return CampaignResult(stats.strikes, hits, stats.attempts, state.complete, total_power)


def simulate(campaigns: int, seed: int, game: Game, player: Player) -> list[CampaignResult]:
    rng = random.Random(seed)
    return [simulate_campaign(rng, game, player) for _ in range(campaigns)]


def percentile(values: list[int], share: float) -> int:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


def summary(values: list[int]) -> str:
    return (
        f"mean {statistics.mean(values):.1f}, median {statistics.median(values):g}, "
        f"p10 {percentile(values, 0.1)}, p90 {percentile(values, 0.9)}"
    )


def histogram(values: list[int], width: int = 50, buckets: int = 12) -> list[str]:
    low, high = min(values), max(values)
    size = max(1, -(-(high - low + 1) // buckets))
    counts: dict[int, int] = {}
    for value in values:
        start = low + (value - low) // size * size
        counts[start] = counts.get(start, 0) + 1
    peak = max(counts.values())
    return [
        f"{start:4d}-{start + size - 1:<4d} {'#' * max(1, counts[start] * width // peak)} "
        f"{counts[start]}"
        for start in sorted(counts)
    ]


def report(results: list[CampaignResult]) -> list[str]:
    strikes = [result.strikes for result in results]
    finished = sum(result.complete for result in results)
    power = sum(result.total_power for result in results) / max(1, sum(strikes))
    return [
        f"campaigns: {len(results)}, finished: {finished}, mean strike power: {power:.0f}",
        f"strikes to 100%:  {summary(strikes)}",
        f"hits (not intercepted): {summary([result.hits for result in results])}",
        f"launches: {summary([result.attempts for result in results])}",
        "",
        "strikes to 100% (histogram):",
        *histogram(strikes),
    ]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    defaults = Player()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--campaigns", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--star-rate", type=float, default=defaults.star_rate)
    parser.add_argument("--death-per-km", type=float, default=defaults.death_per_km)
    parser.add_argument("--aim-spread", type=float, default=defaults.aim_spread)
    parser.add_argument("--mode", default=defaults.mode)
    parser.add_argument("--hp-scale", type=float, default=1.0, help="multiply sector HP")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    player = Player(
        star_rate=args.star_rate,
        death_per_km=args.death_per_km,
        aim_spread=args.aim_spread,
        mode=args.mode,
    )
    game = Game.load().with_hp_scale(args.hp_scale)
    results = simulate(args.campaigns, args.seed, game, player)
    print("\n".join(report(results)))


if __name__ == "__main__":
    main()
