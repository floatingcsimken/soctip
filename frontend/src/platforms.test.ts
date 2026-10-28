import { describe, expect, it } from 'vitest'

import { PRESETS, groupPlatforms, presetPlatforms, sameSet, toggleGroup } from './platforms'

describe('platform groups', () => {
  it('keeps only available platforms and collects unknown ones under "Egyéb"', () => {
    const groups = groupPlatforms(['Windows', 'IaaS', 'Quantum'])
    expect(groups.map((g) => [g.label, g.platforms])).toEqual([
      ['Végpontok és szerverek', ['Windows']],
      ['Felhő és identitás', ['IaaS']],
      ['Egyéb', ['Quantum']],
    ])
  })

  it('every preset keeps PRE and drops platforms the release does not have', () => {
    expect(PRESETS.every((p) => p.platforms.includes('PRE'))).toBe(true)
    expect(presetPlatforms(PRESETS[0], ['Windows', 'Linux'])).toEqual(['Windows'])
  })

  it('toggles a whole group', () => {
    expect(toggleGroup(['Windows'], ['Windows', 'Linux'])).toEqual(['Windows', 'Linux'])
    expect(toggleGroup(['IaaS', 'Windows', 'Linux'], ['Windows', 'Linux'])).toEqual(['IaaS'])
  })

  it('compares selections as sets', () => {
    expect(sameSet(['A', 'B'], ['B', 'A'])).toBe(true)
    expect(sameSet(['A'], ['A', 'B'])).toBe(false)
  })
})
