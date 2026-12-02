// "같이 맞추기" question scope: whole groups (`agencies`) plus single singers (`artists`), mixed freely.
// A fully picked group is sent as the group so new singers in it are included; unpicking one singer of
// a picked group turns the rest into single picks, and picking every singer of a group folds them back.

export interface RoomScope {
  agencies: string[]
  artists: number[]
}
export interface ScopeArtist {
  id: number
  group: string
  count: number
}

export type GroupState = 'all' | 'some' | 'none'

function members(artists: ScopeArtist[], group: string) {
  return artists.filter((a) => a.group === group).map((a) => a.id)
}

export function groupState(scope: RoomScope, group: string, artists: ScopeArtist[]): GroupState {
  if (scope.agencies.includes(group)) return 'all'
  const ids = new Set(members(artists, group))
  return scope.artists.some((id) => ids.has(id)) ? 'some' : 'none'
}

export function isArtistPicked(scope: RoomScope, artist: ScopeArtist) {
  return scope.agencies.includes(artist.group) || scope.artists.includes(artist.id)
}

export function pickedInGroup(scope: RoomScope, group: string, artists: ScopeArtist[]) {
  const ids = members(artists, group)
  return scope.agencies.includes(group)
    ? ids.length
    : ids.filter((id) => scope.artists.includes(id)).length
}

/** Group chip: a fully picked group is dropped; otherwise the whole group replaces its single picks. */
export function toggleGroup(scope: RoomScope, group: string, artists: ScopeArtist[]): RoomScope {
  const ids = new Set(members(artists, group))
  const rest = scope.artists.filter((id) => !ids.has(id))
  if (scope.agencies.includes(group))
    return { agencies: scope.agencies.filter((g) => g !== group), artists: rest }
  return { agencies: [...scope.agencies, group], artists: rest }
}

export function toggleArtist(
  scope: RoomScope,
  artist: ScopeArtist,
  artists: ScopeArtist[],
): RoomScope {
  const ids = members(artists, artist.group)
  if (scope.agencies.includes(artist.group))
    return {
      agencies: scope.agencies.filter((g) => g !== artist.group),
      artists: [
        ...scope.artists.filter((id) => !ids.includes(id)),
        ...ids.filter((id) => id !== artist.id),
      ],
    }
  if (scope.artists.includes(artist.id))
    return { agencies: scope.agencies, artists: scope.artists.filter((id) => id !== artist.id) }
  const next = [...scope.artists, artist.id]
  if (ids.length > 1 && ids.every((id) => next.includes(id)))
    return toggleGroup(scope, artist.group, artists)
  return { agencies: scope.agencies, artists: next }
}

/**
 * Titles in scope, summed per picked group and per single singer outside those groups. A song credited
 * to several picked singers is counted once per singer, so this can be a little high; the server draws
 * from the exact list.
 */
export function scopeTitleCount(
  scope: RoomScope,
  total: number,
  groups: { name: string; count: number }[],
  artists: ScopeArtist[],
) {
  if (!scope.agencies.length && !scope.artists.length) return total
  const fromGroups = groups
    .filter((g) => scope.agencies.includes(g.name))
    .reduce((sum, g) => sum + g.count, 0)
  const fromArtists = artists
    .filter((a) => scope.artists.includes(a.id) && !scope.agencies.includes(a.group))
    .reduce((sum, a) => sum + a.count, 0)
  return Math.min(total, fromGroups + fromArtists)
}
