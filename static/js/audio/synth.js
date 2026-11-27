// Tiny Web Audio synth: every game sound is generated here, no audio files are loaded.
const MUTE_KEY = 'gart.muted';
const MASTER_VOLUME = 0.35;

let context = null;
let master = null;
let muted = readMuted();

function readMuted() {
  try {
    return localStorage.getItem(MUTE_KEY) === '1';
  } catch {
    return false;
  }
}

// Browsers only start audio after a user gesture, so the context is created lazily.
export function unlock() {
  if (!context) {
    context = new AudioContext();
    master = context.createGain();
    master.gain.value = muted ? 0 : MASTER_VOLUME;
    master.connect(context.destination);
  }
  if (context.state === 'suspended') context.resume();
}

export function isMuted() {
  return muted;
}

export function toggleMute() {
  muted = !muted;
  try {
    localStorage.setItem(MUTE_KEY, muted ? '1' : '0');
  } catch {
    // Remembering the choice is a convenience only.
  }
  if (master) master.gain.value = muted ? 0 : MASTER_VOLUME;
}

function ready() {
  return context !== null && context.state === 'running' && !muted;
}

function envelope(gain, start, volume, duration) {
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(volume, start + 0.01);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
}

// A pitched blip; `slideTo` bends the pitch over the sound.
export function tone({ freq, duration = 0.15, type = 'sine', volume = 0.5, slideTo, delay = 0 }) {
  if (!ready()) return;
  const start = context.currentTime + delay;
  const osc = context.createOscillator();
  const gain = context.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, start);
  if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, start + duration);
  envelope(gain, start, volume, duration);
  osc.connect(gain).connect(master);
  osc.start(start);
  osc.stop(start + duration + 0.05);
}

let noiseBuffer = null;

function whiteNoise() {
  if (!noiseBuffer) {
    noiseBuffer = context.createBuffer(1, context.sampleRate, context.sampleRate);
    const data = noiseBuffer.getChannelData(0);
    for (let i = 0; i < data.length; i += 1) data[i] = Math.random() * 2 - 1;
  }
  return noiseBuffer;
}

// Filtered noise: blasts, whooshes and flak; `sweepTo` moves the filter over the sound.
export function noise({ duration = 0.3, volume = 0.5, freq = 1200, sweepTo, delay = 0 }) {
  if (!ready()) return;
  const start = context.currentTime + delay;
  const source = context.createBufferSource();
  source.buffer = whiteNoise();
  source.loop = true;
  const filter = context.createBiquadFilter();
  filter.type = 'lowpass';
  filter.frequency.setValueAtTime(freq, start);
  if (sweepTo) filter.frequency.exponentialRampToValueAtTime(sweepTo, start + duration);
  const gain = context.createGain();
  envelope(gain, start, volume, duration);
  source.connect(filter).connect(gain).connect(master);
  source.start(start);
  source.stop(start + duration + 0.05);
}

// A held "stretching rubber" sound: low detuned saws through a resonant filter, with a slow
// wobble and the pitch sinking as the band stretches. Returns a stop() that fades it out.
export function stretch({ freq = 95, sinkTo = 55, seconds = 2, volume = 0.22 } = {}) {
  if (!ready()) return () => {};
  const start = context.currentTime;
  const gain = context.createGain();
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(volume, start + 0.08);
  const filter = context.createBiquadFilter();
  filter.type = 'bandpass';
  filter.Q.value = 6;
  filter.frequency.setValueAtTime(700, start);
  filter.frequency.exponentialRampToValueAtTime(260, start + seconds);
  const wobble = context.createOscillator();
  const depth = context.createGain();
  wobble.frequency.value = 6;
  depth.gain.value = 4;
  wobble.connect(depth);
  const voices = [1, 1.012].map((detune) => {
    const osc = context.createOscillator();
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(freq * detune, start);
    osc.frequency.exponentialRampToValueAtTime(sinkTo * detune, start + seconds);
    depth.connect(osc.frequency);
    osc.connect(filter);
    osc.start(start);
    return osc;
  });
  filter.connect(gain).connect(master);
  wobble.start(start);
  return () => {
    const now = context.currentTime;
    gain.gain.cancelScheduledValues(now);
    gain.gain.setValueAtTime(Math.max(gain.gain.value, 0.0001), now);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.25);
    [...voices, wobble].forEach((osc) => osc.stop(now + 0.3));
  };
}
