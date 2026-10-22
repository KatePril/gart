from collections.abc import Callable

PHYSICS_STEP = 1 / 60
MAX_FRAME_TIME = 0.25


class FixedStepLoop:
    def __init__(
        self,
        update: Callable[[float], None],
        step: float = PHYSICS_STEP,
        max_frame_time: float = MAX_FRAME_TIME,
    ) -> None:
        if step <= 0:
            raise ValueError("step must be positive")
        self.update = update
        self.step = step
        self.max_frame_time = max_frame_time
        self.accumulator = 0.0

    def advance(self, delta_time: float) -> int:
        self.accumulator += min(max(delta_time, 0.0), self.max_frame_time)
        steps = 0
        while self.accumulator >= self.step:
            self.update(self.step)
            self.accumulator -= self.step
            steps += 1
        return steps

    @property
    def alpha(self) -> float:
        return self.accumulator / self.step
