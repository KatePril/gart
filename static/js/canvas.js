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
