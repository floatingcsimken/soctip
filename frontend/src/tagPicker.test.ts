import { describe, expect, it } from 'vitest'

import {
  addTag,
  optionLabel,
  parentTechniques,
  removeTag,
  subTechniques,
  tacticTag,
  tagsText,
  techniqueTag,
} from './tagPicker'
import type { Technique } from './types'

const technique = (id: string, name: string, parent: string | null, tactic_orders: number[]): Technique => ({
  id,
  name,
  parent,
  tactic_orders,
  platforms: [],
  description: '',
})

const CATALOG = [
  technique('T1059', 'Command and Scripting Interpreter', null, [3]),
  technique('T1059.003', 'Windows Command Shell', 'T1059', [3]),
  technique('T1059.001', 'PowerShell', 'T1059', [3]),
  technique('T1003', 'OS Credential Dumping', null, [7]),
  technique('T1078', 'Valid Accounts', null, [1, 4]),
]

describe('tag picker', () => {
  it('lists top-level techniques by name, optionally of one tactic', () => {
    expect(parentTechniques(CATALOG, null).map((t) => t.id)).toEqual(['T1059', 'T1003', 'T1078'])
    expect(parentTechniques(CATALOG, 4).map((t) => t.id)).toEqual(['T1078'])
  })

  it('lists the sub-techniques of one technique by name', () => {
    expect(subTechniques(CATALOG, 'T1059').map((t) => t.id)).toEqual(['T1059.001', 'T1059.003'])
    expect(subTechniques(CATALOG, 'T1003')).toEqual([])
  })

  it('starts the option label with the name', () => {
    expect(optionLabel(CATALOG[2])).toBe('PowerShell (T1059.001)')
  })

  it('adds a tag once and removes it', () => {
    const powershell = techniqueTag(CATALOG[2])
    const tags = addTag(addTag([], powershell), powershell)
    expect(tags).toEqual([{ id: 'T1059.001', label: 'PowerShell' }])
    expect(removeTag(tags, 'T1059.001')).toEqual([])
  })

  it('writes the tags as detection rules do', () => {
    const tags = [techniqueTag(CATALOG[2]), tacticTag({ id: 'TA0002', name: 'Execution', order: 3 })]
    expect(tagsText(tags)).toBe('attack.t1059.001 attack.ta0002')
  })
})
