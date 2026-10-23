import json
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


class ConfigError(Exception):
    pass


class ConfigLoader:

    def __init__(self, data_dir: Path = DATA_DIR) -> None:
        self.data_dir = data_dir
        self._cache: dict[str, Any] = {}

    def load(self, name: str) -> Any:
        if name not in self._cache:
            self._cache[name] = self._read(self.data_dir / name)
        return self._cache[name]

    def load_dir(self, name: str) -> list[Any]:
        directory = self.data_dir / name
        if not directory.is_dir():
            raise ConfigError(f"Config directory not found: {directory}")
        return [self._read(path) for path in sorted(directory.glob("*.json"))]

    def clear(self) -> None:
        self._cache.clear()

    @staticmethod
    def _read(path: Path) -> Any:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ConfigError(f"Config not found: {path}") from None
        except json.JSONDecodeError as error:
            raise ConfigError(f"Invalid JSON in {path}: {error}") from error
