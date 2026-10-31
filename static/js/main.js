import { HEIGHT, WIDTH, setupCanvas } from './canvas.js';
import { createHud } from './hud.js';
import { setupInput } from './input.js';

const ctx = setupCanvas(document.getElementById('game'));
const hud = createHud(ctx);
const FOCUS_Y = HEIGHT * 0.35; // screen row where the camera focus depth is drawn

const OBSTACLE_COLORS = { slab: '#7b8794', beam: '#d9822b', net: '#4fa3a5' };

let state = { scene: null };
const socket = new WebSocket(`ws://${location.host}/ws`);
socket.addEventListener('message', (e) => { state = JSON.parse(e.data); });

setupInput((msg) => {
  if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(msg));
});

function text(str, x, y, size = 24, color = '#9fb3c8', align = 'left') {
  ctx.fillStyle = color;
  ctx.font = `${size}px monospace`;
  ctx.textAlign = align;
  ctx.fillText(str, x, y);
}

function drawFall(s) {
  const ppm = s.pixels_per_meter;
  const toY = (depth) => FOCUS_Y + (depth - s.camera_y) * ppm;
  const toX = (x) => WIDTH / 2 + x * ppm;
  const half = (s.shaft_width / 2) * ppm;

  ctx.fillStyle = '#111a26';
  ctx.fillRect(WIDTH / 2 - half, 0, half * 2, HEIGHT);
  ctx.fillStyle = '#3a4a5e';
  ctx.fillRect(WIDTH / 2 - half - 8, 0, 8, HEIGHT);
  ctx.fillRect(WIDTH / 2 + half, 0, 8, HEIGHT);

  // Depth ticks every 10 m, scrolling with the camera.
  const top = s.camera_y - FOCUS_Y / ppm;
  const bottom = s.camera_y + (HEIGHT - FOCUS_Y) / ppm;
  for (let d = Math.ceil(top / 10) * 10; d < bottom; d += 10) {
    const y = toY(d);
    ctx.fillStyle = '#26354a';
    ctx.fillRect(WIDTH / 2 - half, y, 24, 2);
    text(`${d} m`, WIDTH / 2 - half + 32, y + 6, 14, '#4d6480');
  }

  for (const o of s.obstacles) {
    ctx.fillStyle = OBSTACLE_COLORS[o.kind] ?? '#fff';
    ctx.globalAlpha = o.kind === 'net' ? 0.55 : 1;
    ctx.fillRect(toX(o.x - o.w / 2), toY(o.y), o.w * ppm, o.h * ppm);
    ctx.globalAlpha = 1;
  }

  for (const g of s.gates) {
    const gx = toX(g.x - g.w / 2);
    ctx.fillStyle = '#2f9e6f';
    ctx.fillRect(gx - 8, toY(g.y), 8, g.h * ppm);
    ctx.fillRect(gx + g.w * ppm, toY(g.y), 8, g.h * ppm);
    ctx.globalAlpha = 0.25;
    ctx.fillRect(gx, toY(g.y), g.w * ppm, g.h * ppm);
    ctx.globalAlpha = 1;
    text('LAUNCH', toX(g.x), toY(g.y) - 8, 16, '#2f9e6f', 'center');
  }

  ctx.fillStyle = '#f5e663';
  for (const st of s.stars) {
    ctx.beginPath();
    ctx.arc(toX(st.x), toY(st.y), 7, 0, Math.PI * 2);
    ctx.fill();
  }

  ctx.fillStyle = s.dead ? '#e0524a' : s.slowed ? '#6fb1e8' : '#e8b04a';
  ctx.globalAlpha = s.invulnerable && Math.floor(performance.now() / 100) % 2 ? 0.35 : 1;
  ctx.beginPath();
  ctx.arc(toX(s.x), toY(s.depth), s.body_radius * ppm, 0, Math.PI * 2);
  ctx.fill();
  ctx.globalAlpha = 1;

  hud.draw(s);
  if (s.dead) {
    const msg = s.run_over ? 'Last life lost - back to the start' : 'Destroyed - respawning';
    text(msg, WIDTH / 2, HEIGHT / 2, 36, '#e0524a', 'center');
  }
}

function drawHub(s) {
  const c = s.captions;
  const stats = s.campaign.stats;
  const shown = (value) => (typeof value === 'number' ? Number(value.toFixed(1)) : value);
  text(`${c.destruction}: ${shown(s.campaign.destruction)}%`, 24, 40, 28, '#e8b04a');

  const cellW = 140;
  const cellH = 56;
  s.campaign.sectors.forEach((sector) => {
    const cx = 24 + sector.x * cellW;
    const cy = 80 + sector.y * cellH;
    const color = sector.destroyed ? '#4d6480' : '#9fb3c8';
    const mark = sector.destroyed ? 'X' : `${c.hp} ${shown(sector.hp)}`;
    text(s.labels[sector.type] ?? sector.type, cx, cy, 14, color);
    text(mark, cx, cy + 20, 14, color);
  });

  const infoX = 24 + s.grid.cols * cellW + 40;
  const lines = [
    `${c.attempts}: ${stats.attempts}`,
    `${c.strikes}: ${stats.strikes}`,
    `${c.max_depth}: ${shown(stats.max_depth)}`,
    `${c.total_stars}: ${stats.total_stars}`,
    `${c.tier_max}: ${s.campaign.tier_max}`,
    `${c.max_lives}: ${s.campaign.max_lives}`,
    `${c.mod_unlocked}: ${s.campaign.mod_unlocked ? '+' : '-'}`,
  ];
  lines.forEach((line, i) => text(line, infoX, 100 + i * 32, 20));
  if (s.complete) text(c.operation_complete, 24, HEIGHT - 80, 28, '#2f9e6f');
  text(s.hint, 24, HEIGHT - 30, 22);
}

function render(now) {
  hud.frame(now);
  ctx.clearRect(0, 0, WIDTH, HEIGHT);
  if (state.scene === 'fall') {
    drawFall(state);
  } else if (state.scene === 'menu') {
    text(state.title, WIDTH / 2, HEIGHT / 2 - 20, 64, '#e8b04a', 'center');
    text(state.hint, WIDTH / 2, HEIGHT / 2 + 30, 24, '#9fb3c8', 'center');
  } else if (state.scene === 'hub') {
    drawHub(state);
  } else if (state.scene === 'strike') {
    text('Strike (stub) - RunResult', 24, 40, 28, '#e8b04a');
    Object.entries(state.run_result).forEach(([key, value], i) => {
      const shown = typeof value === 'number' ? Number(value.toFixed(1)) : value;
      text(`${key}: ${shown}`, 24, 90 + i * 32);
    });
    text(state.hint, 24, 90 + 8 * 32);
  } else {
    text('Connecting...', 24, 40);
  }
  requestAnimationFrame(render);
}

requestAnimationFrame(render);
