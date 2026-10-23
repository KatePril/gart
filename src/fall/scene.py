from typing import Any

from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene
from src.fall.camera import Camera, CameraConfig
from src.fall.physics import FallBody, PhysicsConfig


class FallScene(Scene):
    name = "fall"

    def __init__(self, configs: ConfigLoader | None = None) -> None:
        super().__init__()
        self.configs = configs or ConfigLoader()
        data = self.configs.load("physics.json")
        self.physics_config = PhysicsConfig.from_dict(data)
        self.camera_config = CameraConfig.from_dict(data.get("camera", {}))
        self.body = FallBody(self.physics_config)
        self.camera = Camera(self.camera_config)
        self.axis = 0
        # Parameters of the fall phase (stage 3 plugs milestones and hardcore through these).
        self.tier_max = 2
        self.max_lives = 3
        self.mod_unlocked = False
        self.xp_multiplier = 1.0

    def on_enter(
        self,
        tier_max: int = 2,
        max_lives: int = 3,
        mod_unlocked: bool = False,
        xp_multiplier: float = 1.0,
        **_: Any,
    ) -> None:
        self.tier_max = tier_max
        self.max_lives = max_lives
        self.mod_unlocked = mod_unlocked
        self.xp_multiplier = xp_multiplier
        self.body = FallBody(self.physics_config)
        self.camera = Camera(self.camera_config)
        self.camera.snap(self.body.depth)

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        self.axis = axis

    def update(self, dt: float) -> None:
        self.body.step(dt, self.axis)
        self.camera.update(dt, self.body.depth)

    def snapshot(self) -> dict[str, Any]:
        return {
            "depth": self.body.depth,
            "x": self.body.x,
            "speed": self.body.speed,
            "camera_y": self.camera.y,
            "shaft_width": self.physics_config.shaft_width,
            "pixels_per_meter": self.camera_config.pixels_per_meter,
        }
