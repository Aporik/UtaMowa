import { computed, ref } from 'vue'

export type PlaylistMode = 'order' | 'shuffle'

/**
 * Continuous playback over the list as it is currently filtered and sorted. `order` follows the
 * list from the current song; `shuffle` picks songs not played yet in this run (then starts over).
 * The caller decides where a song plays and calls `next` when the player reports that it ended.
 */
export function usePlaylist<T>(all: () => T[], keyOf: (item: T) => string) {
  const active = ref(false)
  // Set by `start(only)` (e.g. starred songs only) and kept until the run stops.
  const only = ref<((item: T) => boolean) | null>(null)
  const items = () => (only.value ? all().filter(only.value) : all())
  const mode = ref<PlaylistMode>('order')
  const played = new Set<string>()

  function pickRandom(exclude: string | null) {
    const list = items()
    let pool = list.filter((item) => !played.has(keyOf(item)) && keyOf(item) !== exclude)
    if (!pool.length) {
      played.clear()
      pool = list.filter((item) => keyOf(item) !== exclude)
    }
    return pool.length ? pool[Math.floor(Math.random() * pool.length)]! : null
  }
  function remember(item: T | null) {
    if (item) played.add(keyOf(item))
    return item
  }
  function start(filter: ((item: T) => boolean) | null = null): T | null {
    only.value = filter
    played.clear()
    const list = items()
    const first = mode.value === 'shuffle' ? pickRandom(null) : (list[0] ?? null)
    active.value = Boolean(first)
    if (!first) only.value = null
    return remember(first)
  }
  /** The song after `currentKey`, or null at the end of the list in order mode. */
  function next(currentKey: string | null): T | null {
    if (!active.value) return null
    if (currentKey) played.add(currentKey)
    if (mode.value === 'shuffle') return remember(pickRandom(currentKey))
    const list = items()
    const index = currentKey ? list.findIndex((item) => keyOf(item) === currentKey) : -1
    return remember(list[index + 1] ?? null)
  }
  function stop() {
    active.value = false
    only.value = null
    played.clear()
  }
  return { active, mode, filtered: computed(() => only.value !== null), start, next, stop }
}
