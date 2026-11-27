// One place for the game's colors: military-technical, muted, with warm accents.
export const PALETTE = {
  shaft: '#111a26',
  wall: '#3a4a5e',
  wallEdge: '#4d6480',
  tick: '#26354a',
  label: '#4d6480',
  text: '#9fb3c8',
  accent: '#e8b04a',
  danger: '#e0524a',
  ok: '#2f9e6f',
  okLight: '#5fe0a0',
  info: '#6fb1e8',
  star: '#f5e663',
  starGlow: 'rgba(245, 230, 99, 0.25)',

  metalLight: '#c9d1d9',
  metal: '#8a96a3',
  metalDark: '#4a5563',
  flame: '#ffb347',
  flameCore: '#fff2c4',
  smoke: 'rgba(150, 160, 170, 0.35)',

  concrete: '#6b7480',
  concreteDark: '#4f5761',
  hazard: '#e8b04a',
  hazardDark: '#2b2f36',
  net: '#4fa3a5',
  netFill: 'rgba(79, 163, 165, 0.18)',
};

// Shaft and wall colors per depth band, from the top band (index 0) to the core.
export const BANDS = [
  { shaft: '#111a26', wall: '#3a4a5e' },
  { shaft: '#14191f', wall: '#5a4a3a' },
  { shaft: '#121a1a', wall: '#3f5a55' },
  { shaft: '#1a1416', wall: '#5e3a3e' },
  { shaft: '#1c1410', wall: '#7a4a2a' },
];
