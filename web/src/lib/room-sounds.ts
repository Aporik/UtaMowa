// Short sound effects for "같이 맞추기", synthesized with Web Audio (no audio files to load).
// Browsers only allow sound after the viewer has interacted with the page; in a room they have
// already typed a name and clicked, so the context can start or resume.

export type RoomSound = 'title' | 'part' | 'wrong' | 'tick' | 'go' | 'start'

const NOTES: Record<RoomSound, { freq: number; at: number; length: number }[]> = {
  // Title: a rising major arpeggio
  title: [
    { freq: 1046.5, at: 0, length: 0.12 },
    { freq: 1318.5, at: 0.08, length: 0.12 },
    { freq: 1568, at: 0.16, length: 0.3 },
  ],
  // Singer or year: a short two-note ding
  part: [
    { freq: 1318.5, at: 0, length: 0.1 },
    { freq: 1760, at: 0.07, length: 0.22 },
  ],
  // Countdown before a clip: one short beep per second, then a higher one when it starts
  tick: [{ freq: 880, at: 0, length: 0.09 }],
  go: [{ freq: 1760, at: 0, length: 0.22 }],
  // The game starts: a quick rising fanfare
  start: [
    { freq: 784, at: 0, length: 0.12 },
    { freq: 1046.5, at: 0.1, length: 0.12 },
    { freq: 1318.5, at: 0.2, length: 0.12 },
    { freq: 1568, at: 0.3, length: 0.4 },
  ],
  // Choice mode, wrong pick: a soft low falling pair
  wrong: [
    { freq: 392, at: 0, length: 0.14 },
    { freq: 311.1, at: 0.12, length: 0.26 },
  ],
}

let context: AudioContext | null = null

function audio(): AudioContext | null {
  if (typeof window === 'undefined' || !('AudioContext' in window)) return null
  context ??= new AudioContext()
  if (context.state === 'suspended') void context.resume().catch(() => undefined)
  return context
}

/** Plays one effect; `mine` (the viewer scored) is a little louder. Never throws. */
export function playRoomSound(sound: RoomSound, mine = false) {
  try {
    const ctx = audio()
    if (!ctx) return
    const start = ctx.currentTime + 0.01
    const peak = mine ? 0.22 : 0.12
    for (const note of NOTES[sound]) {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = sound === 'wrong' || sound === 'tick' ? 'sine' : 'triangle'
      osc.frequency.value = note.freq
      const t = start + note.at
      gain.gain.setValueAtTime(0.0001, t)
      gain.gain.exponentialRampToValueAtTime(peak, t + 0.015)
      gain.gain.exponentialRampToValueAtTime(0.0001, t + note.length)
      osc.connect(gain).connect(ctx.destination)
      osc.start(t)
      osc.stop(t + note.length + 0.02)
    }
  } catch {
    /* sound is optional */
  }
}
