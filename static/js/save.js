const SAVE_KEY = 'gart.campaign.v1';

// Storage can be blocked (private mode, disabled site data), so every access is guarded.
export function readSave() {
  try {
    const raw = localStorage.getItem(SAVE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function writeSave(campaign) {
  try {
    localStorage.setItem(SAVE_KEY, JSON.stringify(campaign));
  } catch {
    // Saving is best effort: the game keeps running without storage.
  }
}
