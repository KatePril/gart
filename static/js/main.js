import { HEIGHT, WIDTH, setupCanvas } from './canvas.js';

const MAX_FRAME_TIME = 0.25;

const ctx = setupCanvas(document.getElementById('game'));
let last = performance.now();

function render(dt) {
  ctx.clearRect(0, 0, WIDTH, HEIGHT);
  ctx.fillStyle = '#9fb3c8';
  ctx.font = '24px monospace';
  ctx.fillText(`Gart  ${(1 / dt).toFixed(0)} fps`, 24, 40);
}

function frame(now) {
  const dt = Math.min((now - last) / 1000, MAX_FRAME_TIME);
  last = now;
  render(dt || 1 / 60);
  requestAnimationFrame(frame);
}

requestAnimationFrame(frame);
