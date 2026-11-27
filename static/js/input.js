const KEYS = new Set([
  'KeyA', 'ArrowLeft', 'KeyD', 'ArrowRight', 'KeyW', 'ArrowUp', 'KeyS', 'ArrowDown',
  'Escape', 'KeyE', 'Tab', 'Space',
]);

// Forwards bound keys to `send` as {type, code}; the server owns the input state.
export function setupInput(send) {
  window.addEventListener('keydown', (e) => {
    if (!KEYS.has(e.code)) return;
    e.preventDefault(); // Tab/Space/arrows must not scroll or move focus
    if (!e.repeat) send({ type: 'key_down', code: e.code });
  });
  window.addEventListener('keyup', (e) => {
    if (!KEYS.has(e.code)) return;
    e.preventDefault();
    send({ type: 'key_up', code: e.code });
  });
  window.addEventListener('blur', () => send({ type: 'release_all' }));
}
