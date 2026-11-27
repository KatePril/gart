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

Controls:

- Menu: W/S or up/down arrows choose an item, Space confirms; Esc or Space closes the controls and about pages.
- Hub: Space launches a fall (or returns to the menu when the campaign is complete), Esc returns to the menu.
- Fall: A/D or arrows steer, Tab shows or hides the telemetry panel (XP to next tier, strike power forecast).
- Strike, target selection: click a region on the map (or A/D to step through sectors); the panel shows the strike preview, what destroying the target gives and why the interception chance is what it is; the FIRE button or Space confirms.
- Strike, aiming: a yellow mark appears inside the target; click or Space freezes the horizontal slider, then the vertical one. Damage is x1.0 on the mark, down to x0.5 one region radius away.
- Strike replay: the shot flies in an arc from the nearest map edge or captured sector, air defense on the way fires at it; Space or a click skips the replay.
- Strike report: Space or a click returns to the hub.
- Journal (briefing, first strike, milestones, final report): Space shows the next entry, then opens the hub.
- Fall: after a death the carrier waits at the checkpoint (or the start) until Space is pressed.
- Fall: Esc pauses and resumes; Space while paused leaves to the hub.
- Fall: E activates the "Непробивність" mod after the 75% milestone (3 s invulnerability, 30 s cooldown).
- E and Tab are ignored in the hub and strike scenes; Esc is ignored in the strike scene.
- Menu: the "Language" item switches between Ukrainian and English; the choice is kept in the browser.
- M mutes or unmutes the sound anywhere (all sounds are synthesized with Web Audio, no audio files).

## Tests and lint

```bash
pytest
pytest --cov=src --cov-report=term-missing
ruff check .
```

## Balance

```bash
python -m tools.balance --campaigns 1000
python -m tools.balance --star-rate 0.5 --death-per-km 0.3 --mode hardcore --hp-scale 0.8
```

Simulates whole campaigns with the real strike code and prints how many strikes it takes to reach 100% (GDD target: ~25-30 successful strikes).

## Layout

- `src/core/` — fixed-step loop, input, scene manager, config loader, game session
- `src/fall/` — physics, camera, shaft, obstacles, stars, XP and tiers, lives, launch gates
- `src/strike/` — tactical map, map regions, flight paths and interception, aiming, strike resolution, sector traits, target insight, report lines, strike scene
- `src/campaign/` — campaign state (`CampaignState`, `to_dict` / `from_dict`), modes, milestones, autosave, hub scene
- `src/menu/` — main menu scene, pause and their texts
- `src/narrative/` — operational journal (`journal.json`), journal scene with rewards and final stats
- `locales/` — `uk.json`, `en.json`: every player-facing text (python-i18n, `src/core/i18n.py`); `data/` files hold only translation keys
- `data/` — `physics.json`, `tiers.json`, `obstacles.json`, `gates.json`, `sectors.json`, `journal.json`, `sections/`
- `tools/` — `balance.py` campaign simulator
- `static/` — canvas client (rendering and key capture only)
- `tests/core/`, `tests/fall/`, `tests/strike/`, `tests/campaign/`
