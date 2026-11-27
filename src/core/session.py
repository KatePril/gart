import asyncio
import json
import os
import random
import time
from typing import Any

from src.campaign.save import SaveTracker, restore
from src.campaign.scene import SEED_LIMIT, HubScene
from src.campaign.state import CampaignState
from src.core import i18n
from src.core.configs import ConfigLoader
from src.core.input import Action, InputState
from src.core.loop import PHYSICS_STEP, FixedStepLoop
from src.core.scenes import Scene, SceneManager
from src.fall.scene import FallScene
from src.menu.pause import PauseControl
from src.menu.scene import MenuScene
from src.narrative.scene import JournalScene
from src.strike.config import StrikeConfig
from src.strike.scene import StrikeScene

DEV_RUN_RESULT_ENV = "GART_DEV_RUN_RESULT"


def read_dev_run_result() -> dict[str, Any] | None:
    raw = os.environ.get(DEV_RUN_RESULT_ENV, "").strip()
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ValueError(f"{DEV_RUN_RESULT_ENV}: invalid JSON ({error.msg})") from error
    if not isinstance(value, dict):
        raise ValueError(f"{DEV_RUN_RESULT_ENV}: must be a JSON object")
    return value


class DevFallScene(Scene):
    name = "fall"

    def __init__(self, run_result: dict[str, Any]) -> None:
        super().__init__()
        self.run_result = dict(run_result)

    def update(self, dt: float) -> None:
        if self.manager is not None:
            self.manager.switch("strike", run_result=dict(self.run_result))


class GameSession:
    def __init__(
        self,
        seed: int | None = None,
        dev_run_result: dict[str, Any] | None = None,
    ) -> None:
        if dev_run_result is None:
            dev_run_result = read_dev_run_result()
        self.input = InputState()
        self.scenes = SceneManager()
        configs = ConfigLoader()
        master = random.Random(seed)
        hub_rng = random.Random(master.randrange(SEED_LIMIT))
        interception_rng = random.Random(master.randrange(SEED_LIMIT))
        mark_rng = random.Random(master.randrange(SEED_LIMIT))
        self.config = StrikeConfig.from_dict(configs.load("sectors.json"))
        self.campaign = CampaignState.new(self.config)
        self.saves = SaveTracker()
        self.hub = HubScene(configs=configs, state=self.campaign, rng=hub_rng)
        self.strike = StrikeScene(
            configs=configs, state=self.campaign, rng=interception_rng, mark_rng=mark_rng
        )
        self.menu = MenuScene(configs=configs, state=self.campaign)
        self.scenes.register(self.menu)
        self.scenes.register(self.hub)
        self.scenes.register(JournalScene(configs=configs, state=self.campaign))
        if dev_run_result is None:
            self.scenes.register(FallScene(configs))
        else:
            self.scenes.register(DevFallScene(dev_run_result))
        self.scenes.register(self.strike)
        self.scenes.switch("menu")
        self.pause = PauseControl(self.scenes)
        self.loop = FixedStepLoop(self._tick)

    def _tick(self, dt: float) -> None:
        pressed = self.input.consume_pressed()
        if self.pause.handle(pressed):
            return
        self.scenes.handle_input(pressed, self.input.axis)
        self.scenes.update(dt)

    def handle_message(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        code = message.get("code", "")
        if kind == "key_down":
            self.input.key_down(code)
        elif kind == "key_up":
            self.input.key_up(code)
        elif kind == "release_all":
            self.input.release_all()
        elif kind == "load":
            self.load_campaign(message.get("state"))
        elif kind == "fire":
            self.input.press(Action.CONFIRM)
        elif kind == "select":
            self._select(message.get("sector_id"))
        elif kind == "language":
            self._set_language(code)

    def _set_language(self, code: Any) -> None:
        if code in i18n.LANGUAGES:
            i18n.set_language(code)

    def _select(self, sector_id: Any) -> None:
        select = getattr(self.scenes.current, "select", None)
        if select is not None and isinstance(sector_id, str):
            select(sector_id)

    def load_campaign(self, data: Any) -> None:
        if self.saves.ready:
            return  # only the first save sent by the client is accepted
        saved = restore(data, self.config)
        if saved is not None:
            self.campaign.copy_from(saved)
            self.menu.on_enter()  # the save arrives after the menu opened: refresh its cursor
        self.saves.start(saved)

    def advance(self, delta_time: float) -> dict[str, Any]:
        self.loop.advance(delta_time)
        snapshot = self.scenes.snapshot()
        snapshot["pause"] = self.pause.snapshot()
        snapshot["language"] = i18n.language()
        snapshot["client_texts"] = dict(i18n.text("client"))
        save = self.saves.changes(self.campaign)
        if save is not None:
            snapshot["save"] = save
        return snapshot

    async def run(self, receive, send) -> None:
        async def reader() -> None:
            while True:
                self.handle_message(await receive())

        reader_task = asyncio.create_task(reader())
        last = time.perf_counter()
        try:
            while not reader_task.done():
                await asyncio.sleep(PHYSICS_STEP)
                now = time.perf_counter()
                await send(self.advance(now - last))
                last = now
        finally:
            reader_task.cancel()
