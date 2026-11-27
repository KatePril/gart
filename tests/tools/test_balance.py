import random

import pytest

from src.campaign.state import CampaignState
from tools import balance
from tools.balance import Game, Player


@pytest.fixture(scope="module")
def game() -> Game:
    return Game.load()


@pytest.fixture
def state(game) -> CampaignState:
    return CampaignState.new(game.strike)


def test_game_loads_real_configs(game):
    assert 0 < game.stars_per_meter < 1
    assert game.strike.milestones


def test_hp_scale_returns_a_scaled_copy(game):
    scaled = game.with_hp_scale(0.5)
    for name, kind in game.strike.types.items():
        assert scaled.strike.types[name].hp == kind.hp * 0.5
        assert scaled.strike.types[name].armor == kind.armor


@pytest.mark.parametrize("wanted", [0.0, 400.0, 2000.0])
def test_player_exits_at_the_first_gate_after_the_wanted_depth(game, wanted):
    player = Player(target_depths=((wanted, 1.0),), depth_spread=0.0)
    depth = balance.gate_depth(random.Random(3), game, player)
    assert wanted <= depth <= wanted + game.gates.max_gap


def test_target_depth_stays_around_the_preferred_depths():
    player = Player(target_depths=((1000, 1.0),), depth_spread=100.0)
    rng = random.Random(1)
    assert all(900 <= balance.target_depth(rng, player) <= 1100 for _ in range(50))


def test_run_reaches_the_gate_with_capped_tier(game, state):
    run = balance.simulate_run(random.Random(5), game, state, Player(death_per_km=0))
    assert run.depth >= game.gates.min_gap
    assert run.lives_left == 3
    assert run.tier <= state.tier_max
    assert run.power == pytest.approx(run.xp * game.progress.coef(run.tier))


def test_run_is_lost_when_every_life_is_spent(game, state):
    assert balance.simulate_run(random.Random(5), game, state, Player(death_per_km=1e6)) is None


def test_hardcore_runs_have_one_life_and_more_xp(game, state):
    state.mode = "hardcore"
    calm = Player(death_per_km=0, star_rate=0)
    run = balance.simulate_run(random.Random(5), game, state, calm)
    assert run.lives_left == 1
    assert run.mode == "hardcore"
    assert run.xp == pytest.approx(run.depth / 10 * 1.5)


def test_target_is_alive_and_worth_the_risk(game, state):
    for sector in state.tactical_map.sectors[1:]:
        sector.destroyed = True
    assert balance.choose_target(state, game, tier=2) is state.tactical_map.sectors[0]


def test_aim_stays_on_the_slider():
    rng = random.Random(1)
    stops = [balance.aim(rng, Player(aim_spread=5.0)) for _ in range(200)]
    assert min(stops) == 0.0 and max(stops) == 1.0


def test_campaign_finishes_and_counts_are_consistent(game):
    result = balance.simulate_campaign(random.Random(2), game, Player())
    assert result.complete
    assert 0 < result.hits <= result.strikes <= result.attempts
    assert result.total_power > 0


def test_same_seed_gives_same_results(game):
    first = balance.simulate(3, 9, game, Player())
    assert first == balance.simulate(3, 9, game, Player())


def test_shipped_balance_hits_the_gdd_target(game):
    results = balance.simulate(60, 1, game, Player())
    hits = [result.hits for result in results]
    assert 25 <= sum(hits) / len(hits) <= 30  # GDD: ~25-30 successful strikes to 100%


def test_summary_and_histogram():
    values = [10, 12, 12, 20, 30]
    assert balance.summary(values) == "mean 16.8, median 12, p10 10, p90 30"
    lines = balance.histogram(values, width=10, buckets=3)
    assert lines[0].startswith("  10-16")
    assert sum(int(line.split()[-1]) for line in lines) == len(values)


def test_main_prints_a_report(capsys):
    balance.main(["--campaigns", "2", "--seed", "4", "--hp-scale", "0.5"])
    out = capsys.readouterr().out
    assert "campaigns: 2, finished: 2" in out
    assert "strikes to 100% (histogram):" in out
