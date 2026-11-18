import { drawText } from './canvas.js';

const PANEL_X = 12;
const LINE = 28;

// Debug HUD: the basic block is always on, Tab toggles extended telemetry.
function modLine(mod) {
  const state = mod.ready ? 'ready (E)' : `${Math.ceil(mod.cooldown)} s`;
  return `mod    ${state}`;
}

export function createHud(ctx) {
  let telemetry = false;
  let fps = 60;
  let last = performance.now();

  window.addEventListener('keydown', (e) => {
    if (e.code === 'Tab' && !e.repeat) telemetry = !telemetry;
  });

  function panel(lines, x) {
    ctx.fillStyle = 'rgba(5, 7, 10, 0.6)';
    ctx.fillRect(x - 12, 8, 290, lines.length * LINE + 14);
    lines.forEach((line, i) => drawText(ctx, line, x, 34 + i * LINE, 20));
  }

  return {
    frame(now) {
      const dt = now - last;
      last = now;
      if (dt > 0) fps += (1000 / dt - fps) * 0.1;
    },

    draw(s) {
      const basic = [
        `depth  ${s.depth.toFixed(0)} m`,
        `XP     ${Math.floor(s.xp)}`,
        `tier   T${s.tier}`,
        `lives  ${'♥'.repeat(s.lives)}${'·'.repeat(s.max_lives - s.lives)}`,
      ];
      if (s.mod.unlocked) basic.push(modLine(s.mod));
      panel(basic, PANEL_X + 12);

      if (!telemetry) return;
      panel([
        `fps         ${fps.toFixed(0)}`,
        `speed       ${s.speed.toFixed(1)} m/s`,
        `power       ${s.power.toFixed(0)}`,
        `stars       ${s.stars_collected}`,
        `checkpoint  ${s.checkpoint} m`,
        `slowed      ${s.slowed ? 'yes' : 'no'}`,
        `invulner.   ${s.invulnerable ? 'yes' : 'no'}`,
      ], PANEL_X + 330);
    },
  };
}
