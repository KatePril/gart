class Slider:
    def __init__(self) -> None:
        self.p = 0.0
        self.direction = 1
        self.stopped = False

    def update(self, dt: float, sweep_time: float) -> None:
        if self.stopped:
            return
        unfolded = self.p if self.direction > 0 else 2.0 - self.p
        unfolded = (unfolded + dt / sweep_time) % 2.0
        if unfolded <= 1.0:
            self.p = unfolded
            self.direction = 1
        else:
            self.p = 2.0 - unfolded
            self.direction = -1

    def stop(self) -> None:
        self.stopped = True
