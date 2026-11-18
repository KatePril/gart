import pytest

from src.core.configs import ConfigError, ConfigLoader
from src.fall.bands import DepthBands
from src.fall.scene import FallScene


@pytest.fixture(scope="module")
def bands() -> DepthBands:
    return DepthBands.from_dict(ConfigLoader().load("bands.json"))


def test_shipped_bands_follow_the_gdd(bands):
    assert [band.name for band in bands.bands] == [
        "Ствол",
        "Арматура",
        "Машинний ярус",
        "Оборонний ярус",
        "Ядро",
    ]


@pytest.mark.parametrize(
    ("depth", "index"), [(-5, 0), (0, 0), (499, 0), (500, 1), (1999, 2), (2000, 3), (9999, 4)]
)
def test_band_index_by_depth(bands, depth, index):
    assert bands.index_at(depth) == index
    assert bands.name_at(depth) == bands.bands[index].name


@pytest.mark.parametrize(
    "data",
    [
        [],
        {},
        {"bands": []},
        {"bands": [{"name": "A"}]},
        {"bands": [{"name": "A", "from_depth": "x"}]},
        {"bands": [{"name": "A", "from_depth": 10}]},
        {"bands": [{"name": "A", "from_depth": 0}, {"name": "B", "from_depth": 0}]},
        {"bands": [{"name": "A", "from_depth": 0}, {"name": "B", "from_depth": -1}]},
    ],
)
def test_invalid_bands(data):
    with pytest.raises(ConfigError) as error:
        DepthBands.from_dict(data)
    assert "bands.json" in str(error.value)


def test_fall_snapshot_reports_the_band():
    scene = FallScene()
    scene.on_enter(seed=1)
    assert (scene.snapshot()["band"], scene.snapshot()["band_name"]) == (0, "Ствол")
    scene.body.depth = 1500
    assert (scene.snapshot()["band"], scene.snapshot()["band_name"]) == (2, "Машинний ярус")
