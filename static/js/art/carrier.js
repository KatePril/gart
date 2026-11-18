import { PALETTE } from './palette.js';

// The carrier is drawn nose-down in units of its body radius `r`;
// each tier is a list of parts, so a new tier is a new list, not new drawing code.

function metal(ctx, halfWidth) {
  const gradient = ctx.createLinearGradient(-halfWidth, 0, halfWidth, 0);
  gradient.addColorStop(0, PALETTE.metalDark);
  gradient.addColorStop(0.35, PALETTE.metalLight);
  gradient.addColorStop(1, PALETTE.metalDark);
  return gradient;
}

function polygon(ctx, points, fill) {
  ctx.fillStyle = fill;
  ctx.beginPath();
  points.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.closePath();
  ctx.fill();
}

function mirrored(ctx, points, fill) {
  polygon(ctx, points, fill);
  polygon(ctx, points.map(([x, y]) => [-x, y]), fill);
}

const sphere = (ctx, r) => {
  const gradient = ctx.createRadialGradient(-0.35 * r, -0.35 * r, 0.1 * r, 0, 0, r);
  gradient.addColorStop(0, PALETTE.metalLight);
  gradient.addColorStop(1, PALETTE.metalDark);
  ctx.fillStyle = gradient;
  ctx.beginPath();
  ctx.arc(0, 0, r, 0, Math.PI * 2);
  ctx.fill();
};

const body = (top, bottom, half) => (ctx, r) => {
  ctx.fillStyle = metal(ctx, half * r);
  ctx.fillRect(-half * r, top * r, half * 2 * r, (bottom - top) * r);
};

const nose = (base, tip, half) => (ctx, r) =>
  polygon(ctx, [[-half * r, base * r], [half * r, base * r], [0, tip * r]], metal(ctx, half * r));

const band = (y) => (ctx, r) => {
  ctx.fillStyle = PALETTE.accent;
  ctx.fillRect(-0.6 * r, y * r, 1.2 * r, 0.18 * r);
};

const fins = (top, span) => (ctx, r) =>
  mirrored(ctx, [[0.5 * r, top * r], [span * r, (top - 0.3) * r], [0.5 * r, (top + 0.9) * r]],
    PALETTE.metalDark);

const wings = (ctx, r) =>
  mirrored(ctx, [[0.5 * r, -0.1 * r], [2.1 * r, -1.0 * r], [1.9 * r, -1.35 * r], [0.5 * r, -0.9 * r]],
    PALETTE.metal);

const flame = (ctx, r, now) => {
  const length = (1.4 + 0.4 * Math.sin(now / 45)) * r;
  polygon(ctx, [[-0.45 * r, -2.0 * r], [0.45 * r, -2.0 * r], [0, -2.0 * r - length]], PALETTE.flame);
  polygon(ctx, [[-0.2 * r, -2.0 * r], [0.2 * r, -2.0 * r], [0, -2.0 * r - length * 0.55]],
    PALETTE.flameCore);
};

const smoke = (ctx, r, now) => {
  ctx.fillStyle = PALETTE.smoke;
  for (let i = 0; i < 4; i += 1) {
    const phase = ((now / 400 + i / 4) % 1);
    ctx.beginPath();
    ctx.arc(Math.sin(i * 2.1) * 0.4 * r, -(3 + phase * 4) * r, (0.4 + phase * 0.6) * r, 0, Math.PI * 2);
    ctx.fill();
  }
};

// T0 Куля, T1 Болванка, T2 Керований снаряд, T3 Дрон-камікадзе, T4 Ракета.
const TIERS = [
  [sphere],
  [body(-1.6, 0.6, 0.6), nose(0.6, 1.6, 0.6)],
  [fins(-1.6, 1.2), body(-1.6, 0.6, 0.6), nose(0.6, 1.6, 0.6), band(-0.4)],
  [wings, fins(-1.6, 0.9), body(-1.6, 0.6, 0.55), nose(0.6, 1.4, 0.55), band(0.1)],
  [smoke, flame, fins(-2.0, 1.3), body(-2.0, 0.8, 0.6), nose(0.8, 1.9, 0.6), band(-0.6)],
];

function shield(ctx, r) {
  ctx.strokeStyle = PALETTE.info;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(0, 0, 2.3 * r, 0, Math.PI * 2);
  ctx.stroke();
}

// `tilt` in -1..1 leans the carrier along its lateral speed.
export function drawCarrier(ctx, { tier, x, y, r, tilt = 0, dead, slowed, invulnerable, now }) {
  const parts = TIERS[Math.max(0, Math.min(tier, TIERS.length - 1))];
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(-tilt * 0.35);
  if (invulnerable && Math.floor(now / 100) % 2) ctx.globalAlpha = 0.45;
  parts.forEach((part) => part(ctx, r, now));
  ctx.globalAlpha = 1;
  if (invulnerable) shield(ctx, r);
  if (slowed) {
    ctx.fillStyle = 'rgba(111, 177, 232, 0.35)';
    ctx.fillRect(-1.2 * r, -2.2 * r, 2.4 * r, 4.4 * r);
  }
  if (dead) {
    ctx.fillStyle = 'rgba(224, 82, 74, 0.6)';
    ctx.beginPath();
    ctx.arc(0, 0, 2 * r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}
