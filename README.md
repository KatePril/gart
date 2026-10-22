# Gart
## Run

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements-dev.txt
uvicorn src.main:app --reload
```

Open http://127.0.0.1:8000

## Tests and lint

```bash
pytest
ruff check .
```

## Layout

- `src/core/` — game loop, input, scene manager, config loader
- `src/fall/` — physics, camera, shaft, obstacles, XP, tiers, lives, gates
- `data/` — `physics.json`, `tiers.json`, `obstacles.json`, `sections/`
- `static/` — canvas client
- `tests/core/`, `tests/fall/`
