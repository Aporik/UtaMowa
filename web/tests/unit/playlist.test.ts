import { describe, expect, it } from 'vitest'
import { usePlaylist } from '@/composables/usePlaylist'

const items = ['a', 'b', 'c', 'd'].map((key) => ({ key }))

describe('usePlaylist', () => {
  it('plays the list from the top and stops at the end in order mode', () => {
    const list = [...items]
    const playlist = usePlaylist(
      () => list,
      (item) => item.key,
    )
    expect(playlist.start()?.key).toBe('a')
    expect(playlist.active.value).toBe(true)
    expect(playlist.next('a')?.key).toBe('b')
    // A song picked by hand continues from there.
    expect(playlist.next('c')?.key).toBe('d')
    expect(playlist.next('d')).toBeNull()
    // Items loaded later (the next page) continue the order.
    list.push({ key: 'e' })
    expect(playlist.next('d')?.key).toBe('e')
  })

  it('shuffles through every song before repeating', () => {
    const playlist = usePlaylist(
      () => items,
      (item) => item.key,
    )
    playlist.mode.value = 'shuffle'
    const seen = [playlist.start()!.key]
    for (let i = 0; i < 3; i++) seen.push(playlist.next(seen.at(-1)!)!.key)
    expect(new Set(seen).size).toBe(4)
    const after = playlist.next(seen.at(-1)!)!.key
    expect(after).not.toBe(seen.at(-1))
  })

  it('plays only the filtered songs (starred) until stopped', () => {
    const starred = new Set(['b', 'd'])
    const playlist = usePlaylist(
      () => items,
      (item) => item.key,
    )
    expect(playlist.start((item) => starred.has(item.key))?.key).toBe('b')
    expect(playlist.filtered.value).toBe(true)
    expect(playlist.next('b')?.key).toBe('d')
    expect(playlist.next('d')).toBeNull()
    playlist.stop()
    expect(playlist.filtered.value).toBe(false)
    expect(playlist.start()?.key).toBe('a')
    expect(playlist.start(() => false)).toBeNull()
    expect(playlist.filtered.value).toBe(false)
  })

  it('does nothing once stopped or with an empty list', () => {
    const playlist = usePlaylist(
      () => items,
      (item) => item.key,
    )
    playlist.start()
    playlist.stop()
    expect(playlist.next('a')).toBeNull()
    const empty = usePlaylist(
      () => [] as { key: string }[],
      (item) => item.key,
    )
    expect(empty.start()).toBeNull()
    expect(empty.active.value).toBe(false)
  })
})
