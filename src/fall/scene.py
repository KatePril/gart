from typing import Any

from src.core.configs import ConfigLoader
from src.core.input import Action
from src.core.scenes import Scene
from src.fall import texts
from src.fall.bands import DepthBands
from src.fall.camera import Camera, CameraConfig
from src.fall.gates import Gate, GateConfig, GateTrack
from src.fall.mod import InvulnerabilityMod, ModConfig
from src.fall.obstacles import Obstacle, ObstacleConfig, ObstacleField
from src.fall.physics import FallBody, PhysicsConfig
from src.fall.progress import ProgressConfig, RunProgress
from src.fall.run_result import RunResult
from src.fall.shaft import ShaftGenerator, load_sections
from src.fall.stars import StarField

VIEW_ABOVE = 20.0  # meters of obstacles sent to the client above/below the camera
VIEW_BELOW = 40.0
RESPAWN_BELOW_GATE = 1.0  # meters under a passed gate where the carrier respawns


class FallScene(Scene):
    name = "fall"

    def __init__(self, configs: ConfigLoader | None = None) -> None:
        super().__init__()
        self.configs = configs or ConfigLoader()
        data = self.configs.load("physics.json")
        self.physics_config = PhysicsConfig.from_dict(data)
        self.camera_config = CameraConfig.from_dict(data.get("camera", {}))
        self.mod_config = ModConfig.from_dict(data.get("mod", {}))
        self.bands = DepthBands.from_dict(self.configs.load("bands.json"))
        self.obstacle_config = ObstacleConfig.from_dict(
            self.configs.load("obstacles.json")
        )
        self.progress_config = ProgressConfig.from_dict(self.configs.load("tiers.json"))
        self.gate_config = GateConfig.from_dict(self.configs.load("gates.json"))
        self.sections = load_sections(self.configs, self.physics_config.shaft_width)
        self.axis = 0
        self.seed: int | None = None
        self.mode = "normal"
        self.last_result: RunResult | None = None
        # Fall parameters the campaign sets through on_enter (milestones, hardcore).
        self.tier_max = 2
        self.max_lives = 3
        self.mod_unlocked = False
        self.xp_multiplier = 1.0
        self._reset()

    def _reset(self) -> None:
        self.body = FallBody(self.physics_config)
        self.camera = Camera(self.camera_config)
        self.camera.snap(self.body.depth)
        self.shaft = ShaftGenerator(self.sections, seed=self.seed)
        self.field = ObstacleField(self.obstacle_config)
        self.stars = StarField()
        self.gates = GateTrack(
            self.gate_config, self.physics_config.shaft_width, seed=self.seed
        )
        self.progress = RunProgress(
            self.progress_config, self.tier_max, self.xp_multiplier
        )
        self.lives = self.max_lives
        self.max_depth = 0.0
        self.checkpoint = 0.0
        self.time = 0.0
        self.dead = False
        self.death_timer = 0.0
        self.awaiting_resume = False  # frozen after a death until Space
        self.invulnerable = 0.0
        self.slow_net: Obstacle | None = None  # the net the carrier tore through
        self.gate_prompt: Gate | None = None  # gate entered, waiting for the player's choice
        self.declined_gate: Gate | None = None
        self.mod = InvulnerabilityMod(self.mod_config, self.mod_unlocked)
        self._extend_shaft()

    def _extend_shaft(self) -> None:
        self.shaft.ensure(self.body.depth)
        # Gates first: obstacles near a gate are left out of the field.
        self.gates.ensure(self.shaft.bottom + self.gate_config.clear_margin)
        self.field.sync(self.shaft.placed, self.gates.bands())
        self.stars.sync(self.shaft.placed)

    def on_enter(
        self,
        tier_max: int = 2,
        max_lives: int = 3,
        mod_unlocked: bool = False,
        xp_multiplier: float = 1.0,
        seed: int | None = None,
        mode: str = "normal",
        **_: Any,
    ) -> None:
        self.mode = mode
        self.tier_max = tier_max
        self.max_lives = max_lives
        self.mod_unlocked = mod_unlocked
        self.xp_multiplier = xp_multiplier
        self.seed = seed
        self._reset()

    @property
    def pause_allowed(self) -> bool:
        return self.gate_prompt is None  # Esc answers the gate prompt instead

    def handle_input(self, pressed: set[Action], axis: int) -> None:
        self.axis = axis
        if self.gate_prompt is not None:
            self._answer_gate(pressed)
            return
        if self.awaiting_resume:
            self.awaiting_resume = Action.CONFIRM not in pressed
            return
        if Action.MOD in pressed and not self.dead:
            self.invulnerable = max(self.invulnerable, self.mod.activate())

    def update(self, dt: float) -> None:
        if self.gate_prompt is not None or self.awaiting_resume:
            return  # the fall is frozen while the player decides
        if self.dead:
            self.death_timer -= dt
            if self.death_timer <= 0:
                self._after_death()
            return
        self.time += dt
        self.invulnerable = max(0.0, self.invulnerable - dt)
        self.mod.update(dt)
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
        if not self.dead:
            self._check_gate()

    def _check_gate(self) -> None:
        gate = self.gates.hit(self.body.x, self.body.depth)
        if gate is not None and gate != self.declined_gate:
            self.gate_prompt = gate

    def _answer_gate(self, pressed: set[Action]) -> None:
        if Action.CONFIRM in pressed:
            self._launch()
        elif Action.PAUSE in pressed:
            self.declined_gate, self.gate_prompt = self.gate_prompt, None

    def _gate_snapshot(self) -> dict[str, str] | None:
        if self.gate_prompt is None:
            return None
        power = texts.GATE_POWER.format(power=self.progress.power, tier=self.progress.tier)
        return {"title": texts.GATE_TITLE, "power": power, "hint": texts.GATE_HINT}

    def build_result(self) -> RunResult:
        return RunResult(
            tier=self.progress.tier,
            xp=self.progress.xp,
            stars=self.progress.stars,
            depth=self.body.depth,
            power=self.progress.power,
            lives_left=self.lives,
            mode=self.mode,
        )

    def _launch(self) -> None:
        self.last_result = self.build_result()
        if self.manager is not None:
            self.manager.switch("strike", run_result=self.last_result.to_dict())

    def _update_checkpoint(self) -> None:
        self.max_depth = max(self.max_depth, self.body.depth)
        gate = self.gates.passed(self.max_depth)  # every gate flown past saves the run
        self.checkpoint = gate.depth + gate.height + RESPAWN_BELOW_GATE if gate else 0.0

    def _resolve_collisions(self) -> None:
        cfg = self.obstacle_config
        for obstacle in self.field.collisions(self.body.x, self.body.depth, self.time):
            if obstacle.kind in cfg.lethal:
                if self.invulnerable <= 0:
                    self._die()
                    return
            elif obstacle.kind == "net":
                self.body.apply_slow(cfg.net_slow_factor, cfg.net_slow_duration)
                self.slow_net = obstacle

    def _slow_net_snapshot(self) -> dict[str, Any] | None:
        if self.slow_net is None or self.body.slow_timer <= 0:
            return None
        return self.slow_net.to_dict(self.time)

    def _die(self) -> None:
        self.dead = True
        self.death_timer = self.physics_config.death_delay
        self.lives -= 1
        if self.lives > 0:
            self.progress.lose_tier(self.checkpoint)

    def _after_death(self) -> None:
        if self.lives <= 0:
            self._reset()  # last life lost: the whole run starts over
        else:
            self._respawn()
        self.awaiting_resume = True

    def _respawn(self) -> None:
        self.body = FallBody(self.physics_config, depth=self.checkpoint)
        self.camera.snap(self.body.depth)
        self.dead = False
        self.invulnerable = self.physics_config.respawn_invulnerability
        self._extend_shaft()

    def _message(self) -> str | None:
        if self.awaiting_resume:
            return texts.MSG_RESUME
        if not self.dead:
            return None
        return texts.MSG_RUN_OVER if self.lives <= 0 else texts.MSG_RESPAWN

    def snapshot(self) -> dict[str, Any]:
        view_top = self.camera.y - VIEW_ABOVE
        view_bottom = self.camera.y + VIEW_BELOW
        return {
            "depth": self.body.depth,
            "x": self.body.x,
            "tilt": self.body.vx / self.physics_config.lateral_max_speed,
            "band": self.bands.index_at(self.body.depth),
            "band_name": self.bands.name_at(self.body.depth),
            "speed": self.body.speed,
            "slowed": self.body.slow_timer > 0,
            "dead": self.dead,
            "invulnerable": self.invulnerable > 0,
            "mod": self.mod.snapshot(),
            "lives": max(self.lives, 0),
            "max_lives": self.max_lives,
            "checkpoint": self.checkpoint,
            "run_over": self.dead and self.lives <= 0,
            "awaiting_resume": self.awaiting_resume,
            "message": self._message(),
            "gate_prompt": self._gate_snapshot(),
            "slow_net": self._slow_net_snapshot(),
            "captions": dict(texts.HUD_CAPTIONS),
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
            "gates": [
                gate.to_dict() for gate in self.gates.in_range(view_top, view_bottom)
            ],
            "xp": self.progress.xp,
            "tier": self.progress.tier,
            "tier_name": self.progress.tier_name,
            "next_tier_xp": self.progress.next_tier_xp,
            "power": self.progress.power,
            "stars_collected": self.progress.stars,
        }
