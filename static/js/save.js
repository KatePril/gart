const SAVE_KEY = 'gart.campaign.v1';
const LANGUAGE_KEY = 'gart.language';

// Storage can be blocked (private mode, disabled site data), so every access is guarded.
function read(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Saving is best effort: the game keeps running without storage.
  }
}

export function readSave() {
  const raw = read(SAVE_KEY);
  try {
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function writeSave(campaign) {
  write(SAVE_KEY, JSON.stringify(campaign));
}

export function readLanguage() {
  return read(LANGUAGE_KEY);
}

export function writeLanguage(code) {
  write(LANGUAGE_KEY, code);
}
