import pytest

from src.core.configs import ConfigError, ConfigLoader
from src.fall.physics import PhysicsConfig
from src.fall.shaft import (
    LOOKAHEAD,
    Section,
    ShaftGenerator,
    load_sections,
    parse_section,
)

WIDTH = PhysicsConfig().shaft_width


@pytest.fixture(scope="module")
def sections():
    return load_sections(ConfigLoader(), WIDTH)


def test_shipped_sections_are_valid(sections):
    assert 10 <= len(sections) <= 12
    assert len({section.id for section in sections}) == len(sections)
    assert any(section.start for section in sections)


def test_first_section_is_start(sections):
    shaft = ShaftGenerator(sections, seed=1)
    shaft.ensure(0)
    assert shaft.placed[0].section.start
    assert not any(placed.section.start for placed in shaft.placed[1:])


def test_sections_are_contiguous_without_overlap(sections):
    for seed in range(20):
        shaft = ShaftGenerator(sections, seed=seed)
        shaft.ensure(3000)
        assert shaft.placed[0].top == 0
        for above, below in zip(shaft.placed, shaft.placed[1:], strict=False):
            assert below.top == pytest.approx(above.bottom)  # no gap, no overlap
            assert below.top >= above.top + above.section.length - 1e-9


def test_lookahead_is_generated(sections):
    shaft = ShaftGenerator(sections, seed=1)
    shaft.ensure(500)
    assert shaft.bottom >= 500 + LOOKAHEAD


def test_ensure_is_idempotent(sections):
    shaft = ShaftGenerator(sections, seed=1)
    shaft.ensure(300)
    count = len(shaft.placed)
    shaft.ensure(300)
    assert len(shaft.placed) == count


def test_same_seed_same_shaft(sections):
    a, b = ShaftGenerator(sections, seed=7), ShaftGenerator(sections, seed=7)
    a.ensure(1000)
    b.ensure(1000)
    assert [p.section.id for p in a.placed] == [p.section.id for p in b.placed]


def test_no_immediate_repeats(sections):
    shaft = ShaftGenerator(sections, seed=3)
    shaft.ensure(5000)
    ids = [placed.section.id for placed in shaft.placed]
    assert all(a != b for a, b in zip(ids, ids[1:], strict=False))


def test_min_depth_respected(sections):
    shaft = ShaftGenerator(sections, seed=5)
    shaft.ensure(3000)
    for placed in shaft.placed[1:]:
        assert placed.section.min_depth <= placed.top


def test_at_lookup(sections):
    shaft = ShaftGenerator(sections, seed=1)
    shaft.ensure(100)
    first = shaft.placed[0]
    assert shaft.at(first.top) is first
    assert shaft.at(first.bottom - 0.01) is first
    assert shaft.at(first.bottom).top == first.bottom
    assert shaft.at(-1) is None


def test_window_of_about_200m_has_10_to_12_sections_worth(sections):
    shaft = ShaftGenerator(sections, seed=1)
    shaft.ensure(0)
    assert LOOKAHEAD <= shaft.bottom < LOOKAHEAD + 40


def test_parse_rejects_obstacle_outside_section():
    data = {
        "id": "x",
        "length": 10,
        "obstacles": [{"type": "slab", "x": 0, "y": 9, "w": 4, "h": 2}],
    }
    with pytest.raises(ConfigError, match="leaves the section"):
        parse_section(data, WIDTH)


def test_parse_rejects_obstacle_outside_shaft():
    data = {
        "id": "x",
        "length": 10,
        "obstacles": [{"type": "slab", "x": 11, "y": 1, "w": 4, "h": 2}],
    }
    with pytest.raises(ConfigError, match="leaves the shaft"):
        parse_section(data, WIDTH)


def test_parse_rejects_missing_and_bad_fields():
    with pytest.raises(ConfigError):
        parse_section({"id": "x"}, WIDTH)
    with pytest.raises(ConfigError, match="positive"):
        parse_section({"id": "x", "length": 0}, WIDTH)


def test_requires_start_section(tmp_path):
    folder = tmp_path / "sections"
    folder.mkdir()
    (folder / "a.json").write_text('{"id": "a", "length": 10}', encoding="utf-8")
    with pytest.raises(ConfigError, match="start section"):
        load_sections(ConfigLoader(tmp_path), WIDTH)


def test_section_defaults():
    section = Section(id="s", length=5)
    assert section.obstacles == () and section.stars == () and not section.start
