import { HEIGHT, WIDTH, setupCanvas } from './canvas.js';
import { createHud } from './hud.js';
import { setupInput } from './input.js';
import { readSave, writeSave } from './save.js';

const ctx = setupCanvas(document.getElementById('game'));
const hud = createHud(ctx);
const FOCUS_Y = HEIGHT * 0.35; // screen row where the camera focus depth is drawn

const CONNECTING = 'Підключення...'; // shown before the server sends any text
const OBSTACLE_COLORS = { slab: '#7b8794', beam: '#d9822b', net: '#4fa3a5' };

let state = { scene: null };
const socket = new WebSocket(`ws://${location.host}/ws`);
socket.addEventListener('open', () => {
  socket.send(JSON.stringify({ type: 'load', state: readSave() }));
});
socket.addEventListener('message', (e) => {
  state = JSON.parse(e.data);
  if (state.save) writeSave(state.save);
});

setupInput((msg) => {
  if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(msg));
});

function text(str, x, y, size = 24, color = '#9fb3c8', align = 'left') {
  ctx.fillStyle = color;
  ctx.font = `${size}px monospace`;
  ctx.textAlign = align;
  ctx.fillText(str, x, y);
}

// Dashed line across the shaft at every checkpoint depth in view.
function drawCheckpoints(s, toY, half, top, bottom) {
  const step = s.checkpoint_interval;
  const first = Math.max(step, Math.ceil(top / step) * step);
  ctx.strokeStyle = '#6fb1e8';
  ctx.setLineDash([12, 8]);
  for (let d = first; d < bottom; d += step) {
    const y = toY(d);
    ctx.beginPath();
    ctx.moveTo(WIDTH / 2 - half, y);
    ctx.lineTo(WIDTH / 2 + half, y);
    ctx.stroke();
    const label = `${s.captions.checkpoint} ${d} ${s.captions.meters}`;
    text(label, WIDTH / 2 + half - 8, y - 8, 14, '#6fb1e8', 'right');
  }
  ctx.setLineDash([]);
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
    text(`${d} ${s.captions.meters}`, WIDTH / 2 - half + 32, y + 6, 14, '#4d6480');
  }
  drawCheckpoints(s, toY, half, top, bottom);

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
    text(s.captions.gate, toX(g.x), toY(g.y) - 8, 16, '#2f9e6f', 'center');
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
  if (s.message) text(s.message, WIDTH / 2, HEIGHT / 2, 36, '#e0524a', 'center');
}

function drawMenuItems(s) {
  s.items.forEach((item, i) => {
    const selected = item.id === s.cursor;
    const color = !item.enabled ? '#4d6480' : selected ? '#e8b04a' : '#9fb3c8';
    const label = selected ? `> ${item.label}` : item.label;
    text(label, WIDTH / 2, 300 + i * 48, 28, color, 'center');
  });
}

function drawMenuLines(lines) {
  lines.forEach((line, i) => text(line, WIDTH / 2, 280 + i * 40, 24, '#9fb3c8', 'center'));
}

function drawMenu(s) {
  text(s.title, WIDTH / 2, 180, 72, '#e8b04a', 'center');
  if (s.page === 'main') drawMenuItems(s);
  else drawMenuLines(s.lines);
  text(s.hint, WIDTH / 2, HEIGHT - 40, 22, '#4d6480', 'center');
}

function drawJournalSection(section, y) {
  text(section.title, 80, y, 24, '#2f9e6f');
  section.lines.forEach((line, i) => text(line, 80, y + 36 + i * 32, 22, '#9fb3c8'));
}

function drawJournal(s) {
  if (!s.entry) return;
  text(`${s.index} / ${s.count}`, WIDTH - 80, 60, 20, '#4d6480', 'right');
  text(s.entry.title, 80, 120, 36, '#e8b04a');
  s.entry.lines.forEach((line, i) => text(line, 80, 190 + i * 36, 24, '#9fb3c8'));
  if (s.section) drawJournalSection(s.section, 230 + s.entry.lines.length * 36);
  text(s.hint, 80, HEIGHT - 40, 22, '#4d6480');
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
    `${c.max_lives}: ${s.lives}`,
    `${c.mod_unlocked}: ${s.campaign.mod_unlocked ? '+' : '-'}`,
    `${c.mode}: ${s.mode_label}`,
  ];
  lines.forEach((line, i) => text(line, infoX, 100 + i * 32, 20));
  if (s.complete) text(c.operation_complete, 24, HEIGHT - 80, 28, '#2f9e6f');
  text(s.hint, 24, HEIGHT - 30, 22);
}

function sliderBar(p, width = 40) {
  const at = Math.min(width - 1, Math.floor(p * width));
  return `[${'-'.repeat(at)}|${'-'.repeat(width - 1 - at)}]`;
}

function drawReport(report, c, name, shown, x, bottom) {
  const lineH = 22;
  const top = 124;
  const lines = report.hits.map((hit) => {
    const source = c[`source_${hit.source}`] ?? hit.source;
    return `${hit.id} ${name(hit.id)}: -${shown(hit.damage)} ${c.hp} ${shown(hit.hp_after)} (${source})`;
  });
  const capacity = Math.max(0, Math.floor((bottom - 24 - 12 - top) / lineH));
  let visible = lines;
  if (lines.length > capacity) {
    const hidden = lines.length - (capacity - 1);
    visible = capacity > 0 ? [...lines.slice(0, capacity - 1), `… +${hidden}`] : [];
  }
  ctx.font = '14px monospace';
  const widest = Math.max(0, ...visible.map((line) => ctx.measureText(line).width));
  const colX = Math.min(x, WIDTH - 24 - widest);
  text(`${c.hits}:`, colX, 100, 18, '#e8b04a');
  visible.forEach((line, i) => text(line, colX, top + i * lineH, 14));
  const below = top + visible.length * lineH + 12;
  ctx.font = '14px monospace';
  let destroyed = `${c.destroyed}: ${report.destroyed.join(', ') || '-'}`;
  if (ctx.measureText(destroyed).width > WIDTH - 24 - colX) {
    while (destroyed.length > 0 && ctx.measureText(`${destroyed}…`).width > WIDTH - 24 - colX) {
      destroyed = destroyed.slice(0, -1);
    }
    destroyed = `${destroyed}…`;
  }
  text(destroyed, colX, below, 14, '#e0524a');
  const after = `${shown(report.destruction_before)}% -> ${shown(report.destruction_after)}%`;
  text(`${c.destruction}: ${after}`, colX, below + 24, 18, '#2f9e6f');
}

function wrapLine(line, maxWidth) {
  const rows = [];
  let current = '';
  line.split(' ').forEach((word) => {
    const next = current ? `${current} ${word}` : word;
    if (current && ctx.measureText(next).width > maxWidth) {
      rows.push(current);
      current = word;
    } else {
      current = next;
    }
  });
  if (current) rows.push(current);
  return rows;
}

function drawReportLines(lines, x, y, limit) {
  ctx.font = '16px monospace';
  const maxWidth = WIDTH - x - 24;
  const all = lines.flatMap((line) => wrapLine(line, maxWidth));
  const capacity = Math.max(0, Math.floor((limit - y) / 20) + 1);
  const rows = all.slice(0, capacity);
  if (all.length > capacity && rows.length > 0) {
    let last = rows[rows.length - 1];
    while (last.length > 0 && ctx.measureText(`${last}…`).width > maxWidth) last = last.slice(0, -1);
    rows[rows.length - 1] = `${last}…`;
  }
  rows.forEach((row, i) => text(row, x, y + i * 20, 16));
}

function drawStrike(s) {
  const c = s.captions;
  const shown = (value) => (typeof value === 'number' ? Number(value.toFixed(1)) : value);
  const byId = Object.fromEntries(s.campaign.sectors.map((sector) => [sector.id, sector]));
  const name = (id) => (id && byId[id] ? s.labels[byId[id].type] ?? byId[id].type : '-');
  text(`${c.tier}: ${s.projectile.tier}   ${c.power}: ${shown(s.projectile.power)}`, 24, 40, 28, '#e8b04a');
  text(
    `${c.direct_damage}: ${shown(s.projectile.direct_damage)}   ${c.splash_pool}: ${shown(s.projectile.splash_pool)}`,
    24,
    66,
    16,
    '#e8b04a',
  );

  const cellW = 140;
  const cellH = 56;
  s.campaign.sectors.forEach((sector) => {
    const cx = 24 + sector.x * cellW;
    const cy = 90 + sector.y * cellH;
    const isCursor = sector.id === s.cursor_id;
    const isTarget = sector.id === s.target_id;
    const color = sector.destroyed ? '#4d6480' : isCursor ? '#f5e663' : isTarget ? '#e0524a' : '#9fb3c8';
    const mark = sector.destroyed ? 'X' : `${c.hp} ${shown(sector.hp)}`;
    const edge = isCursor ? ['>', '<'] : isTarget ? ['[', ']'] : ['', ''];
    text(`${edge[0]}${s.labels[sector.type] ?? sector.type}${edge[1]}`, cx, cy, 14, color);
    text(mark, cx, cy + 20, 14, color);
    if (!sector.destroyed && s.forecast[sector.id] !== undefined) {
      const percent = Math.round(s.forecast[sector.id] * 100);
      text(`${c.forecast}: ${percent}%`, cx, cy + 36, 14, color);
    }
  });

  const infoY = 90 + s.grid.rows * cellH + 30;
  if (s.cursor_id) text(`${c.cursor}: ${name(s.cursor_id)}`, 24, infoY, 22);
  if (s.target_id) text(`${c.target}: ${name(s.target_id)}`, 24, infoY + 32, 22);
  if (s.phase === 'aim_x' || s.phase === 'aim_y') {
    text(`${c.slider_x}: ${sliderBar(s.slider.x)}`, 24, infoY + 64, 22);
    text(`${c.slider_y}: ${sliderBar(s.slider.y)}`, 24, infoY + 96, 22);
  }
  if (s.report) {
    text(`${c.impact}: ${name(s.report.impact_id)}`, 24, infoY + 64, 22, '#e0524a');
    if (s.report.chance !== null) {
      const percent = Math.round(s.report.chance * 100);
      const result = s.report.intercepted ? c.intercepted : c.not_intercepted;
      text(`${c.intercept_chance}: ${percent}%   ${result}`, 24, infoY + 96, 22, '#e8b04a');
    }
    const linesY = infoY + 130;
    drawReport(s.report, c, name, shown, 24 + s.grid.cols * 140 + 40, linesY - 16 - 4);
    drawReportLines(s.report.lines, 24, linesY, HEIGHT - 30 - 22 - 4);
  }
  text(s.hint, 24, HEIGHT - 30, 22);
}

function drawPause(p) {
  ctx.fillStyle = 'rgba(5, 7, 10, 0.75)';
  ctx.fillRect(0, 0, WIDTH, HEIGHT);
  text(p.title, WIDTH / 2, HEIGHT / 2 - 10, 56, '#e8b04a', 'center');
  text(p.hint, WIDTH / 2, HEIGHT / 2 + 40, 24, '#9fb3c8', 'center');
}

function render(now) {
  hud.frame(now);
  ctx.clearRect(0, 0, WIDTH, HEIGHT);
  if (state.scene === 'fall') {
    drawFall(state);
  } else if (state.scene === 'menu') {
    drawMenu(state);
  } else if (state.scene === 'journal') {
    drawJournal(state);
  } else if (state.scene === 'hub') {
    drawHub(state);
  } else if (state.scene === 'strike') {
    drawStrike(state);
  } else {
    text(CONNECTING, 24, 40);
  }
  if (state.pause) drawPause(state.pause);
  requestAnimationFrame(render);
}

requestAnimationFrame(render);
