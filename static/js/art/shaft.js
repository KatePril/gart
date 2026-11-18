import { PALETTE } from './palette.js';

// Shaft objects in screen pixels: (x, y) is the top-left corner, w/h the size.

function clipped(ctx, x, y, w, h, draw) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(x, y, w, h);
  ctx.clip();
  draw();
  ctx.restore();
}

function stripes(ctx, x, y, w, h, gap, color, width) {
  ctx.strokeStyle = color;
  ctx.lineWidth = width;
  for (let s = -h; s < w; s += gap) {
    ctx.beginPath();
    ctx.moveTo(x + s, y + h);
    ctx.lineTo(x + s + h, y);
    ctx.stroke();
  }
}

function slab(ctx, x, y, w, h) {
  ctx.fillStyle = PALETTE.concrete;
  ctx.fillRect(x, y, w, h);
  clipped(ctx, x, y, w, h, () => stripes(ctx, x, y, w, h, 14, PALETTE.concreteDark, 2));
  ctx.strokeStyle = PALETTE.concreteDark;
  ctx.lineWidth = 3;
  ctx.strokeRect(x + 1.5, y + 1.5, w - 3, h - 3);
}

function beam(ctx, x, y, w, h) {
  ctx.fillStyle = PALETTE.hazardDark;
  ctx.fillRect(x, y, w, h);
  clipped(ctx, x, y, w, h, () => stripes(ctx, x, y, w, h, 24, PALETTE.hazard, 10));
  ctx.fillStyle = PALETTE.metalDark;
  ctx.fillRect(x, y, w, 3);
  ctx.fillRect(x, y + h - 3, w, 3);
}

function net(ctx, x, y, w, h) {
  ctx.fillStyle = PALETTE.netFill;
  ctx.fillRect(x, y, w, h);
  ctx.strokeStyle = PALETTE.net;
  ctx.lineWidth = 1;
  for (let gx = x; gx <= x + w; gx += 10) {
    ctx.beginPath();
    ctx.moveTo(gx, y);
    ctx.lineTo(gx, y + h);
    ctx.stroke();
  }
  for (let gy = y; gy <= y + h; gy += 10) {
    ctx.beginPath();
    ctx.moveTo(x, gy);
    ctx.lineTo(x + w, gy);
    ctx.stroke();
  }
}

const OBSTACLES = { slab, beam, net };

const CONE_STRANDS = 9;
const CONE_RINGS = 5;

// The net the carrier tore through stays where it is; from its bottom edge a mesh cone
// stretches to the carrier center, longer and thinner the further the carrier falls.
export function drawNetDrag(ctx, left, right, edgeY, tipX, tipY) {
  if (tipY <= edgeY) return; // still inside the net
  const point = (u, t) => [left + (right - left) * u + (tipX - left - (right - left) * u) * t,
    edgeY + (tipY - edgeY) * t];
  ctx.save();
  ctx.strokeStyle = PALETTE.net;
  ctx.lineWidth = 1;
  ctx.globalAlpha = 0.8;
  for (let i = 0; i < CONE_STRANDS; i += 1) {
    const [x0, y0] = point(i / (CONE_STRANDS - 1), 0);
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(tipX, tipY);
    ctx.stroke();
  }
  for (let j = 1; j < CONE_RINGS; j += 1) {
    const t = j / CONE_RINGS;
    const [x0, y0] = point(0, t);
    const [x1] = point(1, t);
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y0);
    ctx.stroke();
  }
  ctx.fillStyle = PALETTE.netFill;
  ctx.beginPath();
  ctx.moveTo(left, edgeY);
  ctx.lineTo(right, edgeY);
  ctx.lineTo(tipX, tipY);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

export function drawObstacle(ctx, kind, x, y, w, h) {
  const draw = OBSTACLES[kind];
  if (draw) {
    draw(ctx, x, y, w, h);
  } else {
    ctx.fillStyle = PALETTE.danger;
    ctx.fillRect(x, y, w, h);
  }
}

// Launch gate: a metal ring with running green lights, side clamps, a spinning inner ring,
// chevrons pointing the way in and a label plate on top.
const GATE_SEGMENTS = 12;

function gateRing(ctx, cx, cy, rx, ry, now) {
  ctx.lineWidth = 10;
  ctx.strokeStyle = PALETTE.metalDark;
  ctx.beginPath();
  ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
  ctx.stroke();
  const lit = Math.floor(now / 120) % GATE_SEGMENTS;
  ctx.lineWidth = 4;
  for (let i = 0; i < GATE_SEGMENTS; i += 1) {
    const from = (i * Math.PI * 2) / GATE_SEGMENTS + 0.08;
    const to = from + (Math.PI * 2) / GATE_SEGMENTS - 0.16;
    ctx.strokeStyle = (i - lit + GATE_SEGMENTS) % 4 === 0 ? PALETTE.okLight : PALETTE.ok;
    ctx.beginPath();
    ctx.ellipse(cx, cy, rx, ry, 0, from, to);
    ctx.stroke();
  }
}

function gateInside(ctx, cx, cy, rx, ry, now) {
  ctx.fillStyle = 'rgba(47, 158, 111, 0.12)';
  ctx.beginPath();
  ctx.ellipse(cx, cy, rx - 6, ry - 6, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.setLineDash([10, 8]);
  ctx.lineDashOffset = -now / 30;
  ctx.strokeStyle = PALETTE.okLight;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.ellipse(cx, cy, Math.max(1, rx - 18), Math.max(1, ry - 14), 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.setLineDash([]);
}

function chevrons(ctx, cx, cy, now) {
  ctx.lineWidth = 3;
  for (let i = 0; i < 3; i += 1) {
    const y = cy - 12 + i * 12;
    ctx.strokeStyle = Math.floor(now / 200) % 3 === i ? PALETTE.okLight : PALETTE.ok;
    ctx.beginPath();
    ctx.moveTo(cx - 12, y);
    ctx.lineTo(cx, y + 8);
    ctx.lineTo(cx + 12, y);
    ctx.stroke();
  }
}

function clamps(ctx, left, right, cy) {
  for (const x of [left - 6, right + 6]) {
    ctx.fillStyle = PALETTE.metal;
    ctx.fillRect(x - 7, cy - 14, 14, 28);
    ctx.fillStyle = PALETTE.okLight;
    ctx.fillRect(x - 3, cy - 4, 6, 8);
  }
}

function plate(ctx, cx, top, label) {
  ctx.fillStyle = '#0d1a14';
  ctx.fillRect(cx - 40, top - 30, 80, 22);
  ctx.strokeStyle = PALETTE.ok;
  ctx.lineWidth = 1.5;
  ctx.strokeRect(cx - 40, top - 30, 80, 22);
  ctx.fillStyle = PALETTE.okLight;
  ctx.font = '16px monospace';
  ctx.textAlign = 'center';
  ctx.fillText(label, cx, top - 13);
}

export function drawGate(ctx, x, y, w, h, label, now) {
  const cx = x + w / 2;
  const cy = y + h / 2;
  gateRing(ctx, cx, cy, w / 2, h / 2, now);
  gateInside(ctx, cx, cy, w / 2, h / 2, now);
  clamps(ctx, x, x + w, cy);
  chevrons(ctx, cx, cy, now);
  plate(ctx, cx, y, label);
}

export function drawStar(ctx, x, y, now) {
  const pulse = 1 + 0.15 * Math.sin(now / 200 + x);
  ctx.fillStyle = PALETTE.starGlow;
  ctx.beginPath();
  ctx.arc(x, y, 12 * pulse, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = PALETTE.star;
  ctx.beginPath();
  for (let i = 0; i < 10; i += 1) {
    const radius = (i % 2 ? 3 : 7.5) * pulse;
    const angle = -Math.PI / 2 + (i * Math.PI) / 5;
    const px = x + Math.cos(angle) * radius;
    const py = y + Math.sin(angle) * radius;
    if (i) ctx.lineTo(px, py);
    else ctx.moveTo(px, py);
  }
  ctx.closePath();
  ctx.fill();
}
