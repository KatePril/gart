export const WIDTH = 1280;
export const HEIGHT = 720;

// Keeps the 1280x720 logical resolution and scales the element to fit the window.
export function fitCanvas(canvas) {
  const scale = Math.min(window.innerWidth / WIDTH, window.innerHeight / HEIGHT);
  canvas.style.width = `${Math.floor(WIDTH * scale)}px`;
  canvas.style.height = `${Math.floor(HEIGHT * scale)}px`;
}

export function setupCanvas(canvas) {
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  fitCanvas(canvas);
  window.addEventListener('resize', () => fitCanvas(canvas));
  return canvas.getContext('2d');
}

export function drawText(ctx, str, x, y, size = 24, color = '#9fb3c8', align = 'left') {
  ctx.fillStyle = color;
  ctx.font = `${size}px monospace`;
  ctx.textAlign = align;
  ctx.fillText(str, x, y);
}
