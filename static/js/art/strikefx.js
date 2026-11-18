import { drawCarrier } from './carrier.js';

// Replay of one strike on the map: an arcing flight, air defense fire, then a blast.
export const FLIGHT_MS = 1800;
export const BLAST_MS = 1000;
const INTERCEPT_AT = 0.72; // share of the flight where an intercepted strike is shot down
const ARC_HEIGHT = 110; // apex height of the flight, in pixels
const BLAST_RADIUS = 46;

export function showLength() {
  return FLIGHT_MS + BLAST_MS;
}

function lerp(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}

// Ground point, height above it and the on-screen point at flight share `p`.
function arc(origin, impact, p) {
  const ground = lerp(origin, impact, p);
  const height = 4 * p * (1 - p) * ARC_HEIGHT;
  return { ground, height, screen: [ground[0], ground[1] - height] };
}

function shadow(ctx, [x, y], height) {
  const size = 10 - (height / ARC_HEIGHT) * 5;
  ctx.fillStyle = 'rgba(0, 0, 0, 0.45)';
  ctx.beginPath();
  ctx.ellipse(x, y, size, size / 2, 0, 0, Math.PI * 2);
  ctx.fill();
}

function projectile(ctx, origin, impact, p, tier, now) {
  const here = arc(origin, impact, p);
  const ahead = arc(origin, impact, Math.min(1, p + 0.01)).screen;
  const angle = Math.atan2(ahead[1] - here.screen[1], ahead[0] - here.screen[0]) - Math.PI / 2;
  shadow(ctx, here.ground, here.height);
  const r = 7 * (1 + (here.height / ARC_HEIGHT) * 0.7); // closer to the viewer at the apex
  drawCarrier(ctx, { tier, x: here.screen[0], y: here.screen[1], r, angle, now });
  return here.screen;
}

function tracers(ctx, shooters, target, now) {
  ctx.save();
  ctx.lineWidth = 2;
  shooters.forEach(([sx, sy], i) => {
    if (Math.floor(now / 70 + i) % 3 === 0) return; // bursts, not a steady beam
    const miss = Math.sin(now / 90 + i * 2) * 14;
    ctx.strokeStyle = 'rgba(255, 214, 120, 0.85)';
    ctx.setLineDash([6, 10]);
    ctx.lineDashOffset = -now / 4;
    ctx.beginPath();
    ctx.moveTo(sx, sy);
    ctx.lineTo(target[0] + miss, target[1] + miss / 2);
    ctx.stroke();
    ctx.fillStyle = 'rgba(200, 200, 200, 0.5)';
    ctx.beginPath();
    ctx.arc(target[0] + miss * 1.5, target[1] - miss, 5, 0, Math.PI * 2);
    ctx.fill();
  });
  ctx.restore();
}

function burst(ctx, [x, y], share, radius, core) {
  const r = radius * (0.3 + share * 0.9);
  const fire = ctx.createRadialGradient(x, y, 0, x, y, r);
  fire.addColorStop(0, `rgba(255, 242, 196, ${1 - share})`);
  fire.addColorStop(0.4, `rgba(255, 179, 71, ${0.9 * (1 - share)})`);
  fire.addColorStop(1, 'rgba(90, 90, 90, 0)');
  ctx.fillStyle = fire;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = `rgba(255, 220, 160, ${core * (1 - share)})`;
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.arc(x, y, r * 1.4, 0, Math.PI * 2);
  ctx.stroke();
}

// flight: report.flight, already projected to screen points; elapsed: ms since the shot.
export function drawStrikeShow(ctx, flight, elapsed, tier, now) {
  const { origin, impact, shooters, intercepted } = flight;
  const end = intercepted ? INTERCEPT_AT : 1;
  const p = Math.min(end, elapsed / FLIGHT_MS);
  const flying = elapsed < FLIGHT_MS * end;
  if (flying) {
    const position = projectile(ctx, origin, impact, p, tier, now);
    tracers(ctx, shooters, position, now);
    return;
  }
  const share = Math.min(1, (elapsed - FLIGHT_MS * end) / BLAST_MS);
  if (intercepted) {
    burst(ctx, arc(origin, impact, end).screen, share, BLAST_RADIUS * 0.6, 0.4);
  } else {
    burst(ctx, impact, share, BLAST_RADIUS, 1);
  }
}

// When the shot ends: shot down in the air or on the ground.
export function impactTime(flight) {
  return FLIGHT_MS * (flight.intercepted ? INTERCEPT_AT : 1);
}

export function landed(flight, elapsed) {
  return !flight.intercepted && elapsed >= FLIGHT_MS;
}
