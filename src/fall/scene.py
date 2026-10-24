import math
from typing import Any

from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene
from src.fall.camera import Camera, CameraConfig
from src.fall.obstacles import ObstacleConfig, ObstacleField
from src.fall.physics import FallBody, PhysicsConfig
from src.fall.progress import ProgressConfig, RunProgress
from src.fall.shaft import ShaftGenerator, load_sections
from src.fall.stars import StarField

VIEW_ABOVE = 20.0  # meters of obstacles sent to the client above/below the camera
VIEW_BELOW = 40.0


class FallScene(Scene):
    name = "fall"

    def __init__(self, configs: ConfigLoader | None = None) -> None:
        super().__init__()
        self.configs = configs or ConfigLoader()
        data = self.configs.load("physics.json")
        self.physics_config = PhysicsConfig.from_dict(data)
        self.camera_config = CameraConfig.from_dict(data.get("camera", {}))
        self.obstacle_config = ObstacleConfig.from_dict(
            self.configs.load("obstacles.json")
        )
        self.progress_config = ProgressConfig.from_dict(self.configs.load("tiers.json"))
        self.sections = load_sections(self.configs, self.physics_config.shaft_width)
        self.axis = 0
        self.seed: int | None = None
        # Parameters of the fall phase (stage 3 plugs milestones and hardcore through these).
        self.tier_max = 2
        self.max_lives = 3
        self.mod_unlocked = False
        self.xp_multiplier = 1.0
        self._reset()

    def _reset(self) -> None:
        """Starts a fresh run from depth 0 with full lives, XP and stars."""
        self.body = FallBody(self.physics_config)
        self.camera = Camera(self.camera_config)
        self.camera.snap(self.body.depth)
        self.shaft = ShaftGenerator(self.sections, seed=self.seed)
        self.field = ObstacleField(self.obstacle_config)
        self.stars = StarField()
        self.progress = RunProgress(
            self.progress_config, self.tier_max, self.xp_multiplier
        )
        self.lives = self.max_lives
        self.max_depth = 0.0
        self.checkpoint = 0.0
        self.time = 0.0
        self.dead = False
        self.death_timer = 0.0
        self.invulnerable = 0.0
        self._extend_shaft()

    def _extend_shaft(self) -> None:
        self.shaft.ensure(self.body.depth)
        self.field.sync(self.shaft.placed)
        self.stars.sync(self.shaft.placed)

    def on_enter(
        self,
        tier_max: int = 2,
        max_lives: int = 3,
        mod_unlocked: bool = False,
        xp_multiplier: float = 1.0,
        seed: int | None = None,
        **_: Any,
    ) -> None:
        self.tier_max = tier_max
        self.max_lives = max_lives
        self.mod_unlocked = mod_unlocked
        self.xp_multiplier = xp_multiplier
        self.seed = seed
        self._reset()

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        self.axis = axis

    def update(self, dt: float) -> None:
        if self.dead:
            self.death_timer -= dt
            if self.death_timer <= 0:
                self._after_death()
            return
        self.time += dt
        self.invulnerable = max(0.0, self.invulnerable - dt)
        self.body.step(dt, self.axis)
        self.camera.update(dt, self.body.depth)
        self._extend_shaft()
        self._update_checkpoint()
        self.progress.update_depth(self.body.depth)
        picked = self.stars.collect(
            self.body.x, self.body.depth, self.progress_config.pickup_radius
        )
        if picked:
            self.progress.add_stars(len(picked))
        self._resolve_collisions()

    def _update_checkpoint(self) -> None:
        self.max_depth = max(self.max_depth, self.body.depth)
        interval = self.physics_config.checkpoint_interval
        self.checkpoint = math.floor(self.max_depth / interval) * interval

    def _resolve_collisions(self) -> None:
        cfg = self.obstacle_config
        for obstacle in self.field.collisions(self.body.x, self.body.depth, self.time):
            if obstacle.kind in cfg.lethal:
                if self.invulnerable <= 0:
                    self._die()
                    return
            elif obstacle.kind == "net":
                self.body.apply_slow(cfg.net_slow_factor, cfg.net_slow_duration)

    def _die(self) -> None:
        self.dead = True
        self.death_timer = self.physics_config.death_delay
        self.lives -= 1
        if self.lives > 0:
            self.progress.lose_tier()

    def _after_death(self) -> None:
        if self.lives <= 0:
            self._reset()  # last life lost: the whole run starts over
            return
        self._respawn()

    def _respawn(self) -> None:
        """Puts the body back at the last checkpoint, briefly invulnerable."""
        self.body = FallBody(self.physics_config, depth=self.checkpoint)
        self.camera.snap(self.body.depth)
        self.dead = False
        self.invulnerable = self.physics_config.respawn_invulnerability
        self._extend_shaft()

    def snapshot(self) -> dict[str, Any]:
        view_top = self.camera.y - VIEW_ABOVE
        view_bottom = self.camera.y + VIEW_BELOW
        return {
            "depth": self.body.depth,
            "x": self.body.x,
            "speed": self.body.speed,
            "slowed": self.body.slow_timer > 0,
            "dead": self.dead,
            "invulnerable": self.invulnerable > 0,
            "lives": max(self.lives, 0),
            "max_lives": self.max_lives,
            "checkpoint": self.checkpoint,
            "run_over": self.dead and self.lives <= 0,
            "camera_y": self.camera.y,
            "shaft_width": self.physics_config.shaft_width,
            "pixels_per_meter": self.camera_config.pixels_per_meter,
            "body_radius": self.obstacle_config.body_radius,
            "obstacles": [
                obstacle.to_dict(self.time)
                for obstacle in self.field.in_range(view_top, view_bottom)
            ],
            "stars": [
                {"x": star.x, "y": star.y}
                for star in self.stars.in_range(view_top, view_bottom)
            ],
            "xp": self.progress.xp,
            "tier": self.progress.tier,
            "power": self.progress.power,
            "stars_collected": self.progress.stars,
        }
