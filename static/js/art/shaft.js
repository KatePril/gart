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

export function drawObstacle(ctx, kind, x, y, w, h) {
  const draw = OBSTACLES[kind];
  if (draw) {
    draw(ctx, x, y, w, h);
  } else {
    ctx.fillStyle = PALETTE.danger;
    ctx.fillRect(x, y, w, h);
  }
}

// Launch gate: a glowing ring between two wall posts.
export function drawGate(ctx, x, y, w, h, label) {
  ctx.fillStyle = PALETTE.ok;
  ctx.fillRect(x - 8, y, 8, h);
  ctx.fillRect(x + w, y, 8, h);
  ctx.strokeStyle = PALETTE.ok;
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.ellipse(x + w / 2, y + h / 2, w / 2, h / 2, 0, 0, Math.PI * 2);
  ctx.stroke();
  ctx.fillStyle = 'rgba(47, 158, 111, 0.18)';
  ctx.fill();
  ctx.fillStyle = PALETTE.ok;
  ctx.font = '16px monospace';
  ctx.textAlign = 'center';
  ctx.fillText(label, x + w / 2, y - 8);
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
