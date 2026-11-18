import { PALETTE } from './palette.js';

// Tactical map shared by the hub and the strike: one tile per sector.
export const CELL_W = 140;
export const CELL_H = 56;
const PAD = 4;
const ICON = 20;

function dish(ctx, x, y, color) {
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(x + 10, y + 12, 8, Math.PI * 1.1, Math.PI * 1.9);
  ctx.moveTo(x + 10, y + 10);
  ctx.lineTo(x + 10, y + 20);
  ctx.stroke();
}

function tank(ctx, x, y, color) {
  ctx.fillStyle = color;
  ctx.fillRect(x + 3, y + 6, 14, 12);
  ctx.beginPath();
  ctx.ellipse(x + 10, y + 6, 7, 3, 0, 0, Math.PI * 2);
  ctx.fill();
}

function bolt(ctx, x, y, color) {
  ctx.fillStyle = color;
  ctx.beginPath();
  [[12, 1], [4, 11], [9, 11], [7, 19], [16, 8], [11, 8]].forEach(([px, py], i) =>
    i ? ctx.lineTo(x + px, y + py) : ctx.moveTo(x + px, y + py));
  ctx.closePath();
  ctx.fill();
}

function dome(ctx, x, y, color) {
  ctx.fillStyle = color;
  ctx.fillRect(x + 2, y + 13, 16, 6);
  ctx.beginPath();
  ctx.arc(x + 10, y + 13, 7, Math.PI, 0);
  ctx.fill();
}

function command(ctx, x, y, color) {
  ctx.fillStyle = color;
  ctx.fillRect(x + 4, y + 8, 12, 11);
  ctx.fillRect(x + 9, y + 1, 2, 7);
  ctx.fillRect(x + 11, y + 1, 5, 3);
}

const ICONS = {
  air_defense: dish,
  fuel_depot: tank,
  generator: bolt,
  bunker: dome,
  command_center: command,
};

function hpBar(ctx, x, y, w, share) {
  ctx.fillStyle = PALETTE.tick;
  ctx.fillRect(x, y, w, 5);
  ctx.fillStyle = share > 0.5 ? PALETTE.ok : share > 0.25 ? PALETTE.accent : PALETTE.danger;
  ctx.fillRect(x, y, w * share, 5);
}

function rubble(ctx, x, y, w, h) {
  ctx.strokeStyle = PALETTE.wallEdge;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(x + 8, y + 8);
  ctx.lineTo(x + w - 8, y + h - 8);
  ctx.moveTo(x + w - 8, y + 8);
  ctx.lineTo(x + 8, y + h - 8);
  ctx.stroke();
}

function label(ctx, str, x, y, color, size = 13, align = 'left') {
  ctx.fillStyle = color;
  ctx.font = `${size}px monospace`;
  ctx.textAlign = align;
  ctx.fillText(str, x, y);
}

function tile(ctx, sector, x, y, view) {
  const w = CELL_W - PAD * 2;
  const h = CELL_H - PAD * 2;
  const tx = x + PAD;
  const ty = y + PAD;
  ctx.fillStyle = sector.destroyed ? '#0d131c' : '#16212f';
  ctx.fillRect(tx, ty, w, h);
  if (sector.destroyed) {
    rubble(ctx, tx, ty, w, h);
    label(ctx, view.labels[sector.type] ?? sector.type, tx + 6, ty + 16, PALETTE.label);
    return;
  }
  const color = PALETTE.text;
  ICONS[sector.type]?.(ctx, tx + 4, ty + 4, color);
  label(ctx, view.labels[sector.type] ?? sector.type, tx + ICON + 10, ty + 16, color);
  label(ctx, `${Math.ceil(sector.hp)}`, tx + w - 6, ty + 32, PALETTE.label, 12, 'right');
  hpBar(ctx, tx + 6, ty + h - 10, w - 12, sector.hp / sector.max_hp);
  const chance = view.forecast?.[sector.id];
  if (chance !== undefined) {
    label(ctx, `${Math.round(chance * 100)}%`, tx + ICON + 10, ty + 32, riskColor(chance), 12);
  }
}

export function riskColor(chance) {
  if (chance < 0.15) return PALETTE.ok;
  return chance < 0.4 ? PALETTE.accent : PALETTE.danger;
}

// Small cyan marks in the tile corners: this air defense adds to the forecast shown.
function coverMark(ctx, x, y) {
  ctx.fillStyle = PALETTE.info;
  for (const [mx, my] of [[x + PAD + 2, y + PAD + 2], [x + CELL_W - PAD - 8, y + PAD + 2]]) {
    ctx.fillRect(mx, my, 6, 6);
  }
}

function tipFrame(ctx, x, y, now) {
  ctx.save();
  ctx.setLineDash([8, 6]);
  ctx.lineDashOffset = -now / 40;
  frame(ctx, x, y, PALETTE.okLight);
  ctx.restore();
}

function frame(ctx, x, y, color) {
  ctx.strokeStyle = color;
  ctx.lineWidth = 3;
  ctx.strokeRect(x + PAD - 1, y + PAD - 1, CELL_W - PAD * 2 + 2, CELL_H - PAD * 2 + 2);
}

// Aim window and crosshair, all in cell units from the strike snapshot.
function crosshair(ctx, x0, y0, rows, cols, slider) {
  const [wx0, wx1] = slider.window_x;
  const [wy0, wy1] = slider.window_y;
  const px = x0 + (wx0 + slider.x * (wx1 - wx0)) * CELL_W;
  const py = y0 + (wy0 + slider.y * (wy1 - wy0)) * CELL_H;
  ctx.fillStyle = 'rgba(224, 82, 74, 0.12)';
  ctx.fillRect(x0 + wx0 * CELL_W, y0 + wy0 * CELL_H, (wx1 - wx0) * CELL_W, (wy1 - wy0) * CELL_H);
  ctx.strokeStyle = PALETTE.danger;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(px, y0);
  ctx.lineTo(px, y0 + rows * CELL_H);
  if (slider.active === 'y') {
    ctx.moveTo(x0, py);
    ctx.lineTo(x0 + cols * CELL_W, py);
  }
  ctx.stroke();
}

// Flight path from the launch point to the target, through cell centers.
function flightPath(ctx, x0, y0, path, now) {
  const center = ([x, y]) => [x0 + (x + 0.5) * CELL_W, y0 + (y + 0.5) * CELL_H];
  ctx.save();
  ctx.strokeStyle = PALETTE.accent;
  ctx.lineWidth = 3;
  ctx.setLineDash([12, 8]);
  ctx.lineDashOffset = -now / 25;
  ctx.beginPath();
  path.map(center).forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.stroke();
  const [sx, sy] = center(path[0]);
  ctx.setLineDash([]);
  ctx.fillStyle = PALETTE.accent;
  ctx.beginPath();
  ctx.arc(sx, sy, 6, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

// view: {sectors, labels, grid, forecast?, cursorId?, targetId?, slider?, coveringIds?, tipId?, path?}
export function drawSectorMap(ctx, x0, y0, view, now = 0) {
  const covering = new Set(view.coveringIds ?? []);
  view.sectors.forEach((sector) => {
    const x = x0 + sector.x * CELL_W;
    const y = y0 + sector.y * CELL_H;
    tile(ctx, sector, x, y, view);
    if (covering.has(sector.id)) coverMark(ctx, x, y);
    if (sector.id === view.tipId) tipFrame(ctx, x, y, now);
    if (sector.id === view.targetId) frame(ctx, x, y, PALETTE.danger);
    if (sector.id === view.cursorId) frame(ctx, x, y, PALETTE.star);
  });
  if (view.path?.length) flightPath(ctx, x0, y0, view.path, now);
  if (view.slider?.active) crosshair(ctx, x0, y0, view.grid.rows, view.grid.cols, view.slider);
}
