import { describe, expect, it } from 'vitest'

import { groupItems, knownSelection, selectedPlatforms, toggle } from './environment'
import type { EnvironmentItem } from './types'

const item = (id: string, group: string, platforms: string[]): EnvironmentItem => ({ id, label: id, group, platforms })

const ITEMS = [
  item('windows', 'Végpontok', ['Windows']),
  item('entra', 'Identitás', ['Identity Provider']),
  item('linux', 'Végpontok', ['Linux']),
  item('adfs', 'Identitás', ['Identity Provider', 'Windows']),
]

describe('environment', () => {
  it('groups the items in catalog order', () => {
    expect(groupItems(ITEMS).map((g) => [g.label, g.items.map((i) => i.id)])).toEqual([
      ['Végpontok', ['windows', 'linux']],
      ['Identitás', ['entra', 'adfs']],
    ])
  })

  it('shows each platform of the selection once', () => {
    expect(selectedPlatforms(ITEMS, ['adfs', 'windows'])).toEqual(['Identity Provider', 'Windows'])
    expect(selectedPlatforms(ITEMS, [])).toEqual([])
  })

  it('toggles an item', () => {
    expect(toggle(['windows'], 'linux')).toEqual(['windows', 'linux'])
    expect(toggle(['windows', 'linux'], 'windows')).toEqual(['linux'])
  })

  it('forgets remembered items the catalog no longer has', () => {
    expect(knownSelection(ITEMS, ['linux', 'mainframe'])).toEqual(['linux'])
  })
})
