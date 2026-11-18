// Turns the difference between two server snapshots into the names of sounds to play.

function pauseSounds(before, after) {
  if (after.pause && !before.pause) return ['slowEnd'];
  if (before.pause && !after.pause && after.slowed) return ['slow'];
  return [];
}

function fallSounds(before, after) {
  if (after.pause || before.pause) return pauseSounds(before, after);
  const sounds = [];
  if (after.stars_collected > before.stars_collected) sounds.push('star');
  if (after.dead && !before.dead) sounds.push('death');
  if (after.slowed && !before.slowed) sounds.push('slow');
  if (before.slowed && !after.slowed) sounds.push('slowEnd');
  if (after.gate_prompt && !before.gate_prompt) sounds.push('gate');
  if (after.checkpoint > before.checkpoint) sounds.push('checkpoint');
  if (before.mod?.ready && after.mod && !after.mod.ready) sounds.push('shield');
  return sounds;
}

function strikeSounds(before, after) {
  if (after.cursor_id && after.cursor_id !== before.cursor_id) return ['tick'];
  if (before.phase === 'select' && after.phase === 'aim_x') return ['lock'];
  if (before.phase === 'aim_x' && after.phase === 'aim_y') return ['tick'];
  return [];
}

function journalSounds(before, after) {
  const id = after.entry?.id;
  const fresh = id && id !== before.entry?.id;
  return fresh && (id.startsWith('milestone') || id === 'final') ? ['milestone'] : [];
}

export function snapshotSounds(before, after) {
  if (!before || before.scene !== after.scene) {
    const leftFall = before?.scene === 'fall' && before.slowed ? ['slowEnd'] : [];
    if (after.scene === 'fall') return [...leftFall, 'launch'];
    if (leftFall.length) return leftFall;
    return after.scene === 'journal' ? journalSounds({}, after) : [];
  }
  if (after.scene === 'fall') return fallSounds(before, after);
  if (after.scene === 'strike') return strikeSounds(before, after);
  if (after.scene === 'journal') return journalSounds(before, after);
  if (after.scene === 'menu' && after.cursor !== before.cursor) return ['tick'];
  return [];
}
