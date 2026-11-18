import { WIDTH, drawText } from './canvas.js';

const PANEL_X = 24;
const PANEL_W = 360;
const LINE = 28;
const TELEMETRY_X = WIDTH - PANEL_W + 4; // right of the shaft, clear of the play area

// Fall HUD: the basic block is always on, extended telemetry shows while Tab is held.
function modLine(s, c) {
  const state = s.mod.ready ? c.mod_ready : `${Math.ceil(s.mod.cooldown)} ${c.seconds}`;
  return `${c.mod}: ${state}`;
}

function nextTierLine(s, c) {
  if (s.next_tier_xp === null) return `${c.next_tier}: ${c.tier_cap}`;
  return `${c.next_tier}: ${Math.ceil(s.next_tier_xp - s.xp)} XP`;
}

function basicLines(s, c) {
  const lines = [
    `${c.depth}: ${s.depth.toFixed(0)} ${c.meters}`,
    `${c.xp}: ${Math.floor(s.xp)}`,
    `${c.tier}: T${s.tier} · ${s.tier_name}`,
    `${c.band}: ${s.band_name}`,
    `${c.lives}: ${'♥'.repeat(s.lives)}${'·'.repeat(s.max_lives - s.lives)}`,
  ];
  if (s.mod.unlocked) lines.push(modLine(s, c));
  return lines;
}

function telemetryLines(s, c, fps) {
  const flag = (value) => (value ? c.yes : c.no);
  return [
    nextTierLine(s, c),
    `${c.power}: ${s.power.toFixed(0)}`,
    `${c.speed}: ${s.speed.toFixed(1)} ${c.speed_unit}`,
    `${c.stars}: ${s.stars_collected}`,
    `${c.checkpoint}: ${s.checkpoint} ${c.meters}`,
    `${c.slowed}: ${flag(s.slowed)}`,
    `${c.invulnerable}: ${flag(s.invulnerable)}`,
    `${c.fps}: ${fps.toFixed(0)}`,
  ];
}

export function createHud(ctx) {
  let telemetry = false;
  let fps = 60;
  let last = performance.now();

  window.addEventListener('keydown', (e) => {
    if (e.code === 'Tab') telemetry = true;
  });
  window.addEventListener('keyup', (e) => {
    if (e.code === 'Tab') telemetry = false;
  });
  window.addEventListener('blur', () => {
    telemetry = false;
  });

  function panel(lines, x) {
    ctx.fillStyle = 'rgba(5, 7, 10, 0.6)';
    ctx.fillRect(x - 12, 8, PANEL_W, lines.length * LINE + 14);
    lines.forEach((line, i) => drawText(ctx, line, x, 34 + i * LINE, 20));
  }

  return {
    frame(now) {
      const dt = now - last;
      last = now;
      if (dt > 0) fps += (1000 / dt - fps) * 0.1;
    },

    draw(s) {
      const c = s.captions;
      panel(basicLines(s, c), PANEL_X);
      if (telemetry) panel(telemetryLines(s, c, fps), TELEMETRY_X);
    },
  };
}
