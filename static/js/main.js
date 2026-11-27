import { HEIGHT, WIDTH, setupCanvas } from './canvas.js';
import { createHud } from './hud.js';
import { setupInput } from './input.js';
import { readLanguage, readSave, writeLanguage, writeSave } from './save.js';
import { drawCarrier } from './art/carrier.js';
import { BANDS } from './art/palette.js';
import { MAP_H, MAP_W, drawSectorMap, regionAt, riskColor } from './art/map.js';
import { drawGate, drawNetDrag, drawObstacle, drawStar } from './art/shaft.js';
import { drawStrikeShow, impactTime, landed, showLength } from './art/strikefx.js';
import { snapshotSounds } from './audio/events.js';
import { play } from './audio/sfx.js';
import { isMuted, toggleMute, unlock } from './audio/synth.js';

const ctx = setupCanvas(document.getElementById('game'));
const hud = createHud(ctx);
const FOCUS_Y = HEIGHT * 0.35; // screen row where the camera focus depth is drawn

const CONNECTING = '…'; // shown before the server sends any text, so it needs no language

let state = { scene: null };
let regions = null; // map region shapes, loaded once
fetch('/api/regions').then((r) => r.json()).then((data) => { regions = data; });
const socket = new WebSocket(`ws://${location.host}/ws`);
socket.addEventListener('open', () => {
  const language = readLanguage();
  if (language) socket.send(JSON.stringify({ type: 'language', code: language }));
  socket.send(JSON.stringify({ type: 'load', state: readSave() }));
});

// The server owns the language; the client keeps the choice and the page title in sync.
function applyLanguage(s) {
  if (!s.language || s.language === document.documentElement.lang) return;
  document.documentElement.lang = s.language;
  document.title = s.client_texts.title;
  writeLanguage(s.language);
}
socket.addEventListener('message', (e) => {
  const before = state;
  state = JSON.parse(e.data);
  if (state.save) writeSave(state.save);
  applyLanguage(state);
  snapshotSounds(before, state).forEach(play);
});

window.addEventListener('keydown', (e) => {
  unlock();
  if (e.code === 'KeyM' && !e.repeat) toggleMute();
});
window.addEventListener('pointerdown', unlock);

let show = null; // the strike replay being played: {key, start}

function playing() {
  return show !== null && performance.now() - show.start < showLength();
}

// Space or a click during the replay skips it instead of leaving the report.
function isSkip(msg) {
  return msg.type === 'fire' || (msg.type === 'key_down' && msg.code === 'Space');
}

function send(msg) {
  if (playing() && isSkip(msg)) {
    show.start = -Infinity;
    return;
  }
  if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(msg));
}

// Milliseconds into the replay of the current report, or null when nothing plays.
function replayTime(s, now) {
  if (s.phase !== 'report' || !s.report?.flight) {
    show = null;
    return null;
  }
  const key = s.campaign.stats.strikes;
  if (!show || show.key !== key) {
    show = { key, start: now, flak: now, ended: false };
    play('launch');
  }
  const elapsed = now - show.start;
  replaySounds(s.report.flight, elapsed, now);
  return elapsed < showLength() ? elapsed : null;
}

const FLAK_EVERY_MS = 160;

function replaySounds(flight, elapsed, now) {
  if (show.ended) return;
  if (elapsed >= impactTime(flight)) {
    show.ended = true;
    play(flight.intercepted ? 'airBurst' : 'blast');
  } else if (flight.shooters.length && now - show.flak > FLAK_EVERY_MS) {
    show.flak = now;
    play('flak');
  }
}

// What the map shows during the replay: the sectors and craters from before the blast.
function replayView(s, elapsed) {
  const flight = s.report.flight;
  if (elapsed === null || landed(flight, elapsed)) {
    return { sectors: s.campaign.sectors, craters: s.campaign.craters };
  }
  const before = Object.fromEntries(flight.sectors_before.map((item) => [item.id, item]));
  const sectors = s.campaign.sectors.map((sector) => ({ ...sector, ...before[sector.id] }));
  const craters = flight.intercepted ? s.campaign.craters : s.campaign.craters.slice(0, -1);
  return { sectors, craters };
}

function replayOverlay(s, elapsed, now) {
  const flight = s.report.flight;
  return (project, centers) => drawStrikeShow(ctx, {
    origin: project(flight.origin),
    impact: project(flight.impact),
    shooters: flight.shooters.map((id) => centers[id]).filter(Boolean),
    intercepted: flight.intercepted,
  }, elapsed, s.projectile.tier, now);
}

setupInput(send);

const STRIKE_MAP = { x: 24, y: 76 };

// Mouse on the strike screen: pick a region, press the fire button, or click to stop the aim.
function onStrikeClick(point) {
  const [px, py] = point;
  const b = FIRE_BUTTON;
  if (state.phase !== 'select') {
    send({ type: 'fire' });
  } else if (px >= b.x && px <= b.x + b.w && py >= b.y && py <= b.y + b.h) {
    send({ type: 'fire' });
  } else {
    const id = regionAt(STRIKE_MAP.x, STRIKE_MAP.y, regions, point);
    if (id) send({ type: 'select', sector_id: id });
  }
}

const canvas = document.getElementById('game');
canvas.addEventListener('click', (e) => {
  const rect = canvas.getBoundingClientRect();
  const point = [(e.clientX - rect.left) * (WIDTH / rect.width), (e.clientY - rect.top) * (HEIGHT / rect.height)];
  if (state.scene === 'strike') onStrikeClick(point);
});

function text(str, x, y, size = 24, color = '#9fb3c8', align = 'left') {
  ctx.fillStyle = color;
  ctx.font = `${size}px monospace`;
  ctx.textAlign = align;
  ctx.fillText(str, x, y);
}

// Every launch gate saves the run once flown past: a dashed line marks the respawn point.
function drawCheckpoints(s, toY, half) {
  ctx.strokeStyle = '#6fb1e8';
  ctx.setLineDash([12, 8]);
  for (const g of s.gates) {
    const y = toY(g.y + g.h + 1);
    ctx.beginPath();
    ctx.moveTo(WIDTH / 2 - half, y);
    ctx.lineTo(WIDTH / 2 + half, y);
    ctx.stroke();
    text(s.captions.checkpoint, WIDTH / 2 + half - 8, y + 16, 14, '#6fb1e8', 'right');
  }
  ctx.setLineDash([]);
}

function drawFall(s) {
  const ppm = s.pixels_per_meter;
  const toY = (depth) => FOCUS_Y + (depth - s.camera_y) * ppm;
  const toX = (x) => WIDTH / 2 + x * ppm;
  const half = (s.shaft_width / 2) * ppm;

  const band = BANDS[Math.min(s.band, BANDS.length - 1)];
  ctx.fillStyle = band.shaft;
  ctx.fillRect(WIDTH / 2 - half, 0, half * 2, HEIGHT);
  ctx.fillStyle = band.wall;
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
  drawCheckpoints(s, toY, half);

  const now = performance.now();
  for (const o of s.obstacles) {
    drawObstacle(ctx, o.kind, toX(o.x - o.w / 2), toY(o.y), o.w * ppm, o.h * ppm);
  }
  for (const g of s.gates) {
    drawGate(ctx, toX(g.x - g.w / 2), toY(g.y), g.w * ppm, g.h * ppm, s.captions.gate, now);
  }
  for (const st of s.stars) drawStar(ctx, toX(st.x), toY(st.y), now);
  if (s.slow_net) {
    const n = s.slow_net;
    drawNetDrag(ctx, toX(n.x - n.w / 2), toX(n.x + n.w / 2), toY(n.y + n.h), toX(s.x), toY(s.depth));
  }

  drawCarrier(ctx, {
    tier: s.tier,
    x: toX(s.x),
    y: toY(s.depth),
    r: s.body_radius * ppm,
    tilt: s.tilt,
    dead: s.dead,
    invulnerable: s.invulnerable,
    now,
  });

  hud.draw(s);
  if (s.message) text(s.message, WIDTH / 2, HEIGHT / 2, 36, '#e0524a', 'center');
  if (s.gate_prompt) drawGatePrompt(s.gate_prompt);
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

  drawSectorMap(ctx, 24, 64, regions, {
    sectors: s.campaign.sectors,
    craters: s.campaign.craters,
    labels: s.labels,
  });

  const infoX = 24 + MAP_W + 40;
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

  const now = performance.now();
  const elapsed = replayTime(s, now);
  const view = s.report ? replayView(s, elapsed) : s.campaign;
  drawSectorMap(ctx, STRIKE_MAP.x, STRIKE_MAP.y, regions, {
    sectors: view.sectors,
    craters: view.craters,
    overlay: elapsed === null ? null : replayOverlay(s, elapsed, now),
    labels: s.labels,
    grid: s.grid,
    forecast: s.forecast,
    cursorId: s.cursor_id,
    targetId: s.target_id,
    slider: s.slider,
    coveringIds: s.explanation?.covering_ids,
    tipId: s.explanation?.tip_id,
    path: s.explanation?.path,
    origin: s.explanation?.origin,
    aim: elapsed === null ? s.aim : { mark: s.aim.mark },
  }, now);
  if (s.insight && s.explanation) drawTargetPanel(s);

  const infoY = 76 + MAP_H + 30;
  if (s.phase === 'select') drawLegend(s, infoY - 8);
  if (s.target_id) text(`${c.target}: ${name(s.target_id)}`, 24, infoY + 32, 22);
  if (s.phase === 'aim_x' || s.phase === 'aim_y') {
    text(`${c.slider_x}: ${sliderBar(s.slider.x)}`, 24, infoY + 64, 22);
    text(`${c.slider_y}: ${sliderBar(s.slider.y)}`, 24, infoY + 96, 22);
  }
  if (elapsed !== null) {
    text(c.skip, 24, HEIGHT - 30, 22);
    return;
  }
  if (s.report) {
    const accuracy = Math.round((s.aim.accuracy ?? 1) * 100);
    text(`${c.impact}: ${name(s.report.impact_id)}   ${c.accuracy}: ${accuracy}%`, 24, infoY + 64, 22, '#e0524a');
    if (s.report.chance !== null) {
      const percent = Math.round(s.report.chance * 100);
      const result = s.report.intercepted ? c.intercepted : c.not_intercepted;
      text(`${c.intercept_chance}: ${percent}%   ${result}`, 24, infoY + 96, 22, '#e8b04a');
    }
    const linesY = infoY + 130;
    drawReport(s.report, c, name, shown, 24 + MAP_W + 40, linesY - 16 - 4);
    drawReportLines(s.report.lines, 24, linesY, HEIGHT - 30 - 22 - 4);
  }
  text(s.hint, 24, HEIGHT - 30, 22);
}

// Splits `str` into lines of at most `width` characters, breaking at spaces.
function wrap(str, width) {
  const lines = [''];
  for (const word of str.split(' ')) {
    const last = lines[lines.length - 1];
    if (last && last.length + word.length + 1 > width) lines.push(word);
    else lines[lines.length - 1] = last ? `${last} ${word}` : word;
  }
  return lines;
}

const PANEL_WIDTH = 32; // characters per line in the target panel right of the map
const PANEL_X = 24 + MAP_W + 20;
const FIRE_BUTTON = { x: PANEL_X, y: HEIGHT - 120, w: 300, h: 44 };

// Writes wrapped lines downwards from `y` and returns the next free line.
function writer(x, y) {
  let line = y;
  const write = (str, color, size = 15) => {
    for (const part of wrap(str, PANEL_WIDTH)) {
      text(part, x, line, size, color);
      line += size + 5;
    }
  };
  return { write, gap: (px) => { line += px; } };
}

function drawTargetPanel(s) {
  const info = s.insight;
  const e = s.explanation;
  const c = s.captions;
  const { write, gap } = writer(PANEL_X, 96);
  write(info.title, '#e8b04a', 22);
  info.facts.forEach((fact) => write(fact, '#9fb3c8'));
  gap(8);
  write(c.insight_strike, '#e8b04a', 16);
  info.strike.forEach((line) => write(line, '#9fb3c8'));
  gap(8);
  write(c.insight_destroy, '#e8b04a', 16);
  write(info.destroy, '#5fe0a0');
  gap(8);
  write(c.explain_title, '#e8b04a', 16);
  e.lines.forEach((line, i) => write(line, i === e.lines.length - 1 ? riskColor(e.chance) : '#9fb3c8'));
  if (e.tip) write(e.tip, '#5fe0a0');
  if (s.phase === 'select') drawFireButton(c.fire);
}

function drawFireButton(label) {
  const b = FIRE_BUTTON;
  ctx.fillStyle = '#3a1c18';
  ctx.fillRect(b.x, b.y, b.w, b.h);
  ctx.strokeStyle = '#e0524a';
  ctx.lineWidth = 2;
  ctx.strokeRect(b.x, b.y, b.w, b.h);
  text(label, b.x + b.w / 2, b.y + 30, 22, '#e0524a', 'center');
}

function drawLegend(s, y) {
  s.legend.forEach((line, i) => text(line, 24, y + i * 18, 13, '#4d6480'));
}

function drawGatePrompt(p) {
  ctx.fillStyle = 'rgba(5, 7, 10, 0.8)';
  ctx.fillRect(WIDTH / 2 - 300, HEIGHT / 2 - 90, 600, 180);
  ctx.strokeStyle = '#2f9e6f';
  ctx.lineWidth = 2;
  ctx.strokeRect(WIDTH / 2 - 300, HEIGHT / 2 - 90, 600, 180);
  text(p.title, WIDTH / 2, HEIGHT / 2 - 40, 36, '#2f9e6f', 'center');
  text(p.power, WIDTH / 2, HEIGHT / 2 + 10, 24, '#e8b04a', 'center');
  text(p.hint, WIDTH / 2, HEIGHT / 2 + 55, 20, '#9fb3c8', 'center');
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
  if (isMuted() && state.client_texts) text(state.client_texts.muted, WIDTH - 16, HEIGHT - 12, 14, '#4d6480', 'right');
  requestAnimationFrame(render);
}

requestAnimationFrame(render);
