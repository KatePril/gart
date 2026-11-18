import pytest

from src.core.configs import ConfigError, ConfigLoader
from src.fall.physics import FallBody, PhysicsConfig
from src.fall.progress import ProgressConfig, RunProgress
from src.fall.scene import FallScene
from src.fall.shaft import PlacedSection, Section
from src.fall.stars import StarField, build_stars


@pytest.fixture(scope="module")
def config():
    return ProgressConfig.from_dict(ConfigLoader().load("tiers.json"))


# --- tiers and power ---


def test_shipped_tiers(config):
    assert [t.threshold for t in config.tiers] == [0, 100, 300, 700, 1500]
    assert [t.coef for t in config.tiers] == [1.0, 1.5, 2.0, 3.0, 4.0]


def test_tier_by_thresholds(config):
    assert config.tier_for_xp(0, 4) == 0
    assert config.tier_for_xp(99.9, 4) == 0
    assert config.tier_for_xp(100, 4) == 1
    assert config.tier_for_xp(299, 4) == 1
    assert config.tier_for_xp(300, 4) == 2
    assert config.tier_for_xp(1500, 4) == 4


def test_tier_max_caps_tier(config):
    assert config.tier_for_xp(5000, 2) == 2
    assert config.tier_for_xp(5000, 0) == 0


def test_tier_max_out_of_range_is_clamped(config):
    assert config.tier_for_xp(5000, 99) == 4
    assert config.tier_for_xp(5000, -3) == 0


def test_power_is_xp_times_coef(config):
    assert config.power(200, 1) == pytest.approx(300)
    assert config.power(300, 2) == pytest.approx(600)
    assert config.power(0, 3) == 0


# --- XP accrual ---


def test_star_gives_ten_xp(config):
    progress = RunProgress(config)
    progress.add_stars(3)
    assert progress.xp == 30
    assert progress.stars == 3


def test_passive_xp_one_per_ten_meters(config):
    progress = RunProgress(config)
    progress.update_depth(9.9)
    assert progress.xp == 0
    progress.update_depth(10)
    assert progress.xp == 1
    progress.update_depth(95)
    assert progress.xp == 9


def test_passive_xp_not_awarded_twice(config):
    progress = RunProgress(config)
    progress.update_depth(100)
    progress.update_depth(100)
    progress.update_depth(50)  # going back up never re-awards or removes
    assert progress.xp == 10


def test_xp_multiplier_applies_to_all_sources(config):
    progress = RunProgress(config, xp_multiplier=1.5)
    progress.add_stars(2)
    progress.update_depth(100)
    assert progress.xp == pytest.approx(2 * 10 * 1.5 + 10 * 1.5)


def test_tier_evolves_t0_to_t2_with_defaults(config):
    progress = RunProgress(config, tier_max=2)
    assert progress.tier == 0
    progress.add_stars(10)  # 100 XP
    assert progress.tier == 1
    progress.add_stars(20)  # 300 XP
    assert progress.tier == 2
    progress.add_stars(100)
    assert progress.tier == 2  # capped by tier_max
    assert progress.power == pytest.approx(progress.xp * 2.0)


# --- config validation ---


def test_config_requires_zero_start():
    with pytest.raises(ConfigError, match="XP 0"):
        ProgressConfig.from_dict({"tiers": [{"threshold": 10, "coef": 1}]})


def test_config_requires_increasing_thresholds():
    data = {"tiers": [{"threshold": 0, "coef": 1}, {"threshold": 0, "coef": 2}]}
    with pytest.raises(ConfigError, match="increasing"):
        ProgressConfig.from_dict(data)


# --- stars in the world ---


def section_with_stars():
    return Section(
        id="s",
        length=20,
        stars=({"x": 0, "y": 5}, {"x": 4, "y": 10}),
    )


def test_build_stars_world_coordinates():
    stars = build_stars(PlacedSection(section_with_stars(), top=100))
    assert [(s.x, s.y) for s in stars] == [(0, 105), (4, 110)]
    assert len({s.id for s in stars}) == 2


def test_star_ids_unique_across_sections():
    section = section_with_stars()
    ids = [s.id for top in (0, 20) for s in build_stars(PlacedSection(section, top))]
    assert len(set(ids)) == len(ids)


def test_collect_within_radius_only():
    field = StarField()
    field.sync([PlacedSection(section_with_stars(), 0)])
    assert field.collect(3, 5, 1.0) == []
    picked = field.collect(0.5, 5.2, 1.0)
    assert len(picked) == 1 and picked[0].y == 5


def test_star_collected_once():
    field = StarField()
    field.sync([PlacedSection(section_with_stars(), 0)])
    assert len(field.collect(0, 5, 1.0)) == 1
    assert field.collect(0, 5, 1.0) == []
    assert all(s.y != 5 for s in field.in_range(0, 20))


def test_sync_keeps_collected_state():
    placed = [PlacedSection(section_with_stars(), 0)]
    field = StarField()
    field.sync(placed)
    field.collect(0, 5, 1.0)
    field.sync(placed + [PlacedSection(section_with_stars(), 20)])
    assert len(field.in_range(0, 100)) == 3


# --- scene integration ---


def test_scene_collects_star_and_gains_xp():
    scene = FallScene()
    scene.on_enter(seed=1)
    star = scene.stars.in_range(0, scene.shaft.bottom)[0]
    scene.body.depth = star.y - 0.01
    scene.body.x = star.x
    scene.update(1 / 60)
    assert scene.progress.stars >= 1
    assert scene.progress.xp >= 10
    assert scene.snapshot()["xp"] == scene.progress.xp


def test_scene_passes_params_to_progress():
    scene = FallScene()
    scene.on_enter(tier_max=4, xp_multiplier=1.5, seed=1)
    assert scene.progress.tier_max == 4
    assert scene.progress.xp_multiplier == 1.5


def test_scene_snapshot_has_progress_fields():
    scene = FallScene()
    scene.on_enter(seed=1)
    snap = scene.snapshot()
    assert {"xp", "tier", "power", "stars", "stars_collected"} <= set(snap)


# --- lateral speed ---


def test_crossing_the_shaft_is_fast():
    cfg = PhysicsConfig.from_dict(ConfigLoader().load("physics.json"))
    body = FallBody(cfg)
    body.x = -cfg.shaft_width / 2
    steps = 0
    while body.x < cfg.shaft_width / 2 - 0.5 and steps < 600:
        body.step(1 / 60, 1)
        steps += 1
    assert steps / 60 < 1.5


def test_shipped_tiers_have_gdd_names():
    config = ProgressConfig.from_dict(ConfigLoader().load("tiers.json"))
    assert [tier.name for tier in config.tiers] == [
        "Куля",
        "Болванка",
        "Керований снаряд",
        "Дрон-камікадзе",
        "Ракета",
    ]


def test_tier_name_defaults_to_empty():
    config = ProgressConfig.from_dict({"tiers": [{"threshold": 0, "coef": 1.0}]})
    assert config.tiers[0].name == ""


def test_next_tier_xp_follows_the_run_and_stops_at_the_cap():
    config = ProgressConfig.from_dict(ConfigLoader().load("tiers.json"))
    progress = RunProgress(config, tier_max=2)
    assert (progress.tier_name, progress.next_tier_xp) == ("Куля", 100)
    progress.xp = 150
    assert (progress.tier_name, progress.next_tier_xp) == ("Болванка", 300)
    progress.xp = 5000
    assert (progress.tier_name, progress.next_tier_xp) == ("Керований снаряд", None)
