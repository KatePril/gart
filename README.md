# Gart

Backend: Python + FastAPI (all game logic). 

Frontend: canvas page served from `static/`.

## Run

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements-dev.txt
uvicorn src.main:app --reload
```

Open http://127.0.0.1:8000

Controls: A/D or arrows to steer, Space to start / confirm, Tab for telemetry.

## Tests and lint

```bash
pytest
pytest --cov=src --cov-report=term-missing
ruff check .
```

## Layout

- `src/core/` — fixed-step loop, input, scene manager, config loader, game session
- `src/fall/` — physics, camera, shaft, obstacles, stars, XP and tiers, lives, launch gates
- `data/` — `physics.json`, `tiers.json`, `obstacles.json`, `gates.json`, `sections/`
- `static/` — canvas client (rendering and key capture only)
- `tests/core/`, `tests/fall/`
