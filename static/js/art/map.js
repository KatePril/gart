import { PALETTE } from './palette.js';

// Tactical map shared by the hub and the strike: every sector is a region polygon
// (shapes come from /api/regions, in grid cell units) drawn into a fixed screen box.
export const MAP_W = 840;
export const MAP_H = 360;

const REGION_FILL = {
  air_defense: '#26393b',
  fuel_depot: '#3a3522',
  generator: '#2b3048',
  bunker: '#2d3643',
  command_center: '#43302a',
};
const BURNT = '#16110d';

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

export function riskColor(chance) {
  if (chance < 0.15) return PALETTE.ok;
  return chance < 0.4 ? PALETTE.accent : PALETTE.danger;
}

function label(ctx, str, x, y, color, size = 12) {
  ctx.fillStyle = color;
  ctx.font = `${size}px monospace`;
  ctx.textAlign = 'center';
  ctx.fillText(str, x, y);
}

// Converts grid cell units into screen pixels inside the map box.
function projector(x0, y0, geometry) {
  const sx = MAP_W / geometry.cols;
  const sy = MAP_H / geometry.rows;
  return ([x, y]) => [x0 + x * sx, y0 + y * sy];
}

function trace(ctx, points) {
  ctx.beginPath();
  points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.closePath();
}

function mixColor(hex, darkness) {
  const n = parseInt(hex.slice(1), 16);
  const channel = (shift) => Math.round(((n >> shift) & 255) * (1 - darkness));
  return `rgb(${channel(16)}, ${channel(8)}, ${channel(0)})`;
}

function scorch(ctx, points, center) {
  ctx.save();
  trace(ctx, points);
  ctx.clip();
  ctx.strokeStyle = '#2a1f17';
  ctx.lineWidth = 2;
  for (let s = -200; s < 200; s += 9) {
    ctx.beginPath();
    ctx.moveTo(center[0] + s, center[1] - 120);
    ctx.lineTo(center[0] + s + 120, center[1] + 120);
    ctx.stroke();
  }
  ctx.restore();
}

function regionShape(ctx, sector, points, center) {
  const share = sector.hp / sector.max_hp;
  const fill = REGION_FILL[sector.type] ?? PALETTE.wall;
  ctx.fillStyle = sector.destroyed ? BURNT : mixColor(fill, (1 - share) * 0.55);
  trace(ctx, points);
  ctx.fill();
  if (sector.destroyed) scorch(ctx, points, center);
  ctx.strokeStyle = '#0b1018';
  ctx.lineWidth = 3;
  trace(ctx, points);
  ctx.stroke();
}

function hpBar(ctx, cx, y, share) {
  const w = 44;
  ctx.fillStyle = PALETTE.tick;
  ctx.fillRect(cx - w / 2, y, w, 4);
  ctx.fillStyle = share > 0.5 ? PALETTE.ok : share > 0.25 ? PALETTE.accent : PALETTE.danger;
  ctx.fillRect(cx - w / 2, y, w * share, 4);
}

function regionInfo(ctx, sector, center, view) {
  const [cx, cy] = center;
  const name = view.labels[sector.type] ?? sector.type;
  if (sector.destroyed) {
    label(ctx, name, cx, cy + 4, PALETTE.label);
    return;
  }
  ICONS[sector.type]?.(ctx, cx - 10, cy - 24, PALETTE.text);
  label(ctx, name, cx, cy + 10, PALETTE.text);
  hpBar(ctx, cx, cy + 15, sector.hp / sector.max_hp);
  const chance = view.forecast?.[sector.id];
  if (chance !== undefined) label(ctx, `${Math.round(chance * 100)}%`, cx, cy + 32, riskColor(chance));
}

function outline(ctx, points, color, width = 3, dash = null, now = 0) {
  ctx.save();
  if (dash) {
    ctx.setLineDash(dash);
    ctx.lineDashOffset = -now / 40;
  }
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  trace(ctx, points);
  ctx.stroke();
  ctx.restore();
}

function coverRing(ctx, [cx, cy]) {
  ctx.strokeStyle = PALETTE.info;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(cx, cy - 14, 17, 0, Math.PI * 2);
  ctx.stroke();
}

// Flight path from the launch point (beyond the edge or in a captured sector) to the target.
function flightPath(ctx, centers, path, origin, now) {
  const cells = path.map(([x, y]) => centers[`x${x}y${y}`]).filter(Boolean);
  const points = origin ? [origin, ...cells] : cells;
  if (!points.length) return;
  ctx.save();
  ctx.strokeStyle = PALETTE.accent;
  ctx.lineWidth = 3;
  ctx.setLineDash([12, 8]);
  ctx.lineDashOffset = -now / 25;
  ctx.beginPath();
  points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = PALETTE.accent;
  ctx.beginPath();
  ctx.arc(points[0][0], points[0][1], 6, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

// Aim window and crosshair, all in cell units from the strike snapshot.
function crosshair(ctx, project, slider) {
  const [wx0, wx1] = slider.window_x;
  const [wy0, wy1] = slider.window_y;
  const [left, top] = project([wx0, wy0]);
  const [right, bottom] = project([wx1, wy1]);
  const [px, py] = project([wx0 + slider.x * (wx1 - wx0), wy0 + slider.y * (wy1 - wy0)]);
  ctx.fillStyle = 'rgba(224, 82, 74, 0.12)';
  ctx.fillRect(left, top, right - left, bottom - top);
  ctx.strokeStyle = PALETTE.danger;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(px, top);
  ctx.lineTo(px, bottom);
  if (slider.active === 'y') {
    ctx.moveTo(left, py);
    ctx.lineTo(right, py);
  }
  ctx.stroke();
}

function inside([px, py], points) {
  let hit = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i, i += 1) {
    const [xi, yi] = points[i];
    const [xj, yj] = points[j];
    if (yi > py !== yj > py && px < ((xj - xi) * (py - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

// The sector id under a screen point, or null outside the map.
export function regionAt(x0, y0, geometry, point) {
  if (!geometry) return null;
  const project = projector(x0, y0, geometry);
  for (const [id, region] of Object.entries(geometry.regions)) {
    if (inside(point, region.polygon.map(project))) return id;
  }
  return null;
}

// The point to hit: a pulsing reticle; after the shot, a cross where it landed.
function aimMarks(ctx, project, aim, now) {
  if (aim.mark) {
    const [mx, my] = project(aim.mark);
    const pulse = 1 + 0.2 * Math.sin(now / 150);
    ctx.strokeStyle = PALETTE.star;
    ctx.lineWidth = 2;
    for (const r of [6, 13 * pulse]) {
      ctx.beginPath();
      ctx.arc(mx, my, r, 0, Math.PI * 2);
      ctx.stroke();
    }
  }
  if (aim.impact) {
    const [ix, iy] = project(aim.impact);
    ctx.strokeStyle = PALETTE.danger;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(ix - 8, iy - 8);
    ctx.lineTo(ix + 8, iy + 8);
    ctx.moveTo(ix + 8, iy - 8);
    ctx.lineTo(ix - 8, iy + 8);
    ctx.stroke();
  }
}

function craters(ctx, project, list, scaleX, scaleY) {
  for (const crater of list) {
    const [x, y] = project([crater.x, crater.y]);
    const rx = crater.r * scaleX;
    const ry = crater.r * scaleY;
    const pit = ctx.createRadialGradient(x, y, 0, x, y, Math.max(rx, ry));
    pit.addColorStop(0, 'rgba(8, 6, 5, 0.95)');
    pit.addColorStop(0.6, 'rgba(30, 22, 16, 0.8)');
    pit.addColorStop(1, 'rgba(30, 22, 16, 0)');
    ctx.fillStyle = pit;
    ctx.beginPath();
    ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
  }
}

// view: {sectors, labels, forecast?, cursorId?, targetId?, slider?, coveringIds?, tipId?, path?, origin?,
//        aim?, craters?, overlay?(project, centers)}
export function drawSectorMap(ctx, x0, y0, geometry, view, now = 0) {
  if (!geometry) return;
  const project = projector(x0, y0, geometry);
  const shapes = {};
  const centers = {};
  for (const [id, region] of Object.entries(geometry.regions)) {
    shapes[id] = region.polygon.map(project);
    centers[id] = project(region.center);
  }
  const covering = new Set(view.coveringIds ?? []);
  view.sectors.forEach((sector) => regionShape(ctx, sector, shapes[sector.id], centers[sector.id]));
  craters(ctx, project, view.craters ?? [], MAP_W / geometry.cols, MAP_H / geometry.rows);
  view.sectors.forEach((sector) => {
    regionInfo(ctx, sector, centers[sector.id], view);
    if (covering.has(sector.id)) coverRing(ctx, centers[sector.id]);
  });
  if (view.tipId) outline(ctx, shapes[view.tipId], PALETTE.okLight, 3, [8, 6], now);
  if (view.targetId) outline(ctx, shapes[view.targetId], PALETTE.danger, 4);
  if (view.cursorId) outline(ctx, shapes[view.cursorId], PALETTE.star, 4);
  if (view.path?.length) flightPath(ctx, centers, view.path, view.origin && project(view.origin), now);
  if (view.slider?.active) crosshair(ctx, project, view.slider);
  if (view.aim) aimMarks(ctx, project, view.aim, now);
  view.overlay?.(project, centers);
}
