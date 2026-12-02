import { describe, expect, it } from 'vitest'
import {
  groupState,
  isArtistPicked,
  pickedInGroup,
  scopeTitleCount,
  toggleArtist,
  toggleGroup,
} from '@/lib/quiz-room-scope'

const artists = [
  { id: 1, group: 'KAMITSUBAKI', count: 10 },
  { id: 2, group: 'KAMITSUBAKI', count: 5 },
  { id: 3, group: 'KAMITSUBAKI', count: 2 },
  { id: 4, group: 'RK Music', count: 7 },
  { id: 5, group: 'others', count: 3 },
]
const none = { agencies: [], artists: [] }

describe('quiz room scope', () => {
  it('mixes single singers from different groups and independents', () => {
    let scope = toggleArtist(none, artists[0]!, artists)
    scope = toggleArtist(scope, artists[3]!, artists)
    scope = toggleArtist(scope, artists[4]!, artists)
    expect(scope).toEqual({ agencies: [], artists: [1, 4, 5] })
    // RK Music and others have one singer each: picking them stays a single pick.
    expect(groupState(scope, 'KAMITSUBAKI', artists)).toBe('some')
    expect(pickedInGroup(scope, 'KAMITSUBAKI', artists)).toBe(1)
    expect(scopeTitleCount(scope, 100, [], artists)).toBe(20)
  })

  it('unpicking one singer of a whole group keeps the rest as single picks', () => {
    const whole = toggleGroup({ agencies: [], artists: [4] }, 'KAMITSUBAKI', artists)
    expect(whole).toEqual({ agencies: ['KAMITSUBAKI'], artists: [4] })
    expect(isArtistPicked(whole, artists[1]!)).toBe(true)
    const partial = toggleArtist(whole, artists[1]!, artists)
    expect(partial).toEqual({ agencies: [], artists: [4, 1, 3] })
    // Picking the last missing singer folds the group back.
    expect(toggleArtist(partial, artists[1]!, artists)).toEqual({
      agencies: ['KAMITSUBAKI'],
      artists: [4],
    })
  })

  it('group chip replaces its single picks and drops a whole group', () => {
    const scope = { agencies: [], artists: [1, 4] }
    expect(toggleGroup(scope, 'KAMITSUBAKI', artists)).toEqual({
      agencies: ['KAMITSUBAKI'],
      artists: [4],
    })
    expect(
      toggleGroup({ agencies: ['KAMITSUBAKI'], artists: [4] }, 'KAMITSUBAKI', artists),
    ).toEqual({
      agencies: [],
      artists: [4],
    })
  })

  it('counts every song when nothing is picked and groups plus outside singers otherwise', () => {
    const groups = [{ name: 'KAMITSUBAKI', count: 15 }]
    expect(scopeTitleCount(none, 100, groups, artists)).toBe(100)
    expect(
      scopeTitleCount({ agencies: ['KAMITSUBAKI'], artists: [1, 4] }, 100, groups, artists),
    ).toBe(22)
  })
})
