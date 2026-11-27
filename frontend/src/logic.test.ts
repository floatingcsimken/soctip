import { describe, expect, it } from 'vitest'

import { formatLift, formatProbability, formatSupport, specificity, specificityTitle } from './format'
import { addObserved, removeObserved, setConfidence } from './observed'
import type { Observed } from './types'

const item = (technique_id: string, confidence = 1): Observed => ({
  technique_id,
  name: technique_id,
  confidence,
  source: 'tag',
})

describe('observed list', () => {
  it('adds new techniques and keeps edited existing ones', () => {
    const list = [item('T1', 0.4)]
    const result = addObserved(list, [item('T1', 0.9), item('T2'), item('T2')])
    expect(result.map((o) => [o.technique_id, o.confidence])).toEqual([
      ['T1', 0.4],
      ['T2', 1],
    ])
  })

  it('clamps confidence to the range the API accepts', () => {
    expect(setConfidence([item('T1')], 'T1', 0)[0].confidence).toBe(0.05)
    expect(setConfidence([item('T1')], 'T1', 3)[0].confidence).toBe(1)
  })

  it('removes a technique', () => {
    expect(removeObserved([item('T1'), item('T2')], 'T1').map((o) => o.technique_id)).toEqual(['T2'])
  })
})

describe('formatting', () => {
  it('uses Hungarian number format', () => {
    expect(formatProbability(0.543)).toBe('54%')
    expect(formatLift(2.14)).toBe('2.1×')
  })

  it('puts the lift into words, with the exact number in the tooltip', () => {
    expect(specificity(2)).toBe('highly specific to this case')
    expect(specificity(1.99)).toBe('somewhat specific to this case')
    expect(specificity(1.25)).toBe('somewhat specific to this case')
    expect(specificity(1.24)).toBe('generic')
    expect(specificity(0.8)).toBe('generic')
    expect(specificity(0.79)).toBe('atypical for this case')
    expect(specificity(0)).toBe('no known attacker uses it')
    expect(specificityTitle(2.14)).toBe('2.1× its usual frequency among known attackers')
    expect(specificityTitle(0)).toMatch(/no known attacker/i)
  })

  it('shortens long support lists', () => {
    expect(formatSupport(['A', 'B'])).toBe('A, B')
    expect(formatSupport(['A', 'B', 'C', 'D', 'E'])).toBe('A, B, C and 2 more')
  })
})
