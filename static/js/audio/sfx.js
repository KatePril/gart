import { noise, stretch, tone } from './synth.js';

const SLOW_SECONDS = 2; // matches the net slow-down in obstacles.json
let stopStretch = null;

function stopSlow() {
  stopStretch?.();
  stopStretch = null;
}

// Named game sounds built from the synth.
export const SOUNDS = {
  star: () => {
    tone({ freq: 880, duration: 0.08, type: 'triangle', volume: 0.35 });
    tone({ freq: 1320, duration: 0.12, type: 'triangle', volume: 0.3, delay: 0.06 });
  },
  death: () => {
    noise({ duration: 0.6, volume: 0.7, freq: 900, sweepTo: 80 });
    tone({ freq: 140, duration: 0.5, type: 'sawtooth', volume: 0.25, slideTo: 40 });
  },
  // Held while the net slows the carrier down; slowEnd fades it out.
  slow: () => {
    stopSlow();
    stopStretch = stretch({ seconds: SLOW_SECONDS });
  },
  slowEnd: stopSlow,
  shield: () => tone({ freq: 300, duration: 0.5, type: 'sine', volume: 0.35, slideTo: 900 }),
  gate: () => {
    tone({ freq: 660, duration: 0.18, type: 'square', volume: 0.12 });
    tone({ freq: 990, duration: 0.3, type: 'square', volume: 0.12, delay: 0.16 });
  },
  // Soft rising "saved" chime, unlike the sharper gate signal.
  checkpoint: () => {
    tone({ freq: 523, duration: 0.18, type: 'sine', volume: 0.3 });
    tone({ freq: 784, duration: 0.28, type: 'sine', volume: 0.3, delay: 0.12 });
    tone({ freq: 1568, duration: 0.35, type: 'triangle', volume: 0.08, delay: 0.2 });
  },
  tick: () => tone({ freq: 1200, duration: 0.03, type: 'square', volume: 0.08 }),
  lock: () => {
    tone({ freq: 500, duration: 0.07, type: 'square', volume: 0.12 });
    tone({ freq: 750, duration: 0.1, type: 'square', volume: 0.12, delay: 0.08 });
  },
  launch: () => noise({ duration: 1.2, volume: 0.35, freq: 400, sweepTo: 3000 }),
  flak: () => noise({ duration: 0.12, volume: 0.25, freq: 3000, sweepTo: 600 }),
  blast: () => {
    noise({ duration: 1.4, volume: 0.9, freq: 1600, sweepTo: 60 });
    tone({ freq: 70, duration: 1.0, type: 'sine', volume: 0.6, slideTo: 30 });
  },
  airBurst: () => noise({ duration: 0.7, volume: 0.6, freq: 2400, sweepTo: 200 }),
  milestone: () => {
    [523, 659, 784, 1047].forEach((freq, i) =>
      tone({ freq, duration: 0.25, type: 'triangle', volume: 0.3, delay: i * 0.12 }));
  },
};

export function play(name) {
  SOUNDS[name]?.();
}
