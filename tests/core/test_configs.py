import pytest

from src.core.configs import ConfigError, ConfigLoader


def test_load_and_cache(tmp_path):
    (tmp_path / "a.json").write_text('{"x": 1}', encoding="utf-8")
    loader = ConfigLoader(tmp_path)
    assert loader.load("a.json") == {"x": 1}
    (tmp_path / "a.json").write_text('{"x": 2}', encoding="utf-8")
    assert loader.load("a.json") == {"x": 1}
    loader.clear()
    assert loader.load("a.json") == {"x": 2}


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        ConfigLoader(tmp_path).load("missing.json")


def test_invalid_json(tmp_path):
    (tmp_path / "bad.json").write_text("{oops", encoding="utf-8")
    with pytest.raises(ConfigError, match="Invalid JSON"):
        ConfigLoader(tmp_path).load("bad.json")


def test_load_dir_sorted(tmp_path):
    sections = tmp_path / "sections"
    sections.mkdir()
    (sections / "02.json").write_text('{"id": 2}', encoding="utf-8")
    (sections / "01.json").write_text('{"id": 1}', encoding="utf-8")
    assert ConfigLoader(tmp_path).load_dir("sections") == [{"id": 1}, {"id": 2}]


def test_load_dir_missing(tmp_path):
    with pytest.raises(ConfigError):
        ConfigLoader(tmp_path).load_dir("sections")
