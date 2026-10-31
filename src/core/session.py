import asyncio
import random
import time
from typing import Any

from src.campaign.scene import SEED_LIMIT, HubScene
from src.campaign.state import CampaignState
from src.core.configs import ConfigLoader
from src.core.input import InputState
from src.core.loop import PHYSICS_STEP, FixedStepLoop
from src.core.scenes import SceneManager
from src.core.stubs import MenuScene, StrikeScene
from src.fall.scene import FallScene
from src.strike.config import StrikeConfig


class GameSession:

    def __init__(self, seed: int | None = None) -> None:
        self.input = InputState()
        self.scenes = SceneManager()
        configs = ConfigLoader()
        master = random.Random(seed)
        hub_rng = random.Random(master.randrange(SEED_LIMIT))
        state = CampaignState.new(StrikeConfig.from_dict(configs.load("sectors.json")))
        self.scenes.register(MenuScene())
        self.scenes.register(HubScene(configs=configs, state=state, rng=hub_rng))
        self.scenes.register(FallScene(configs))
        self.scenes.register(StrikeScene())
        self.scenes.switch("menu")
        self.loop = FixedStepLoop(self._tick)

    def _tick(self, dt: float) -> None:
        self.scenes.handle_input(self.input.consume_pressed(), self.input.axis)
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

    def advance(self, delta_time: float) -> dict[str, Any]:
        self.loop.advance(delta_time)
        return self.scenes.snapshot()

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
