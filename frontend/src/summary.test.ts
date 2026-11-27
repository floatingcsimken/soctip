import { describe, expect, it } from 'vitest'

import { summarize } from './summary'
import type { AnalyzeResponse } from './types'

const EMPTY: AnalyzeResponse = { observed: [], next_steps: [], missed_steps: [], mitigations: [] }

describe('summarize', () => {
  it('lists the top next step and the top mitigation, not the current phase', () => {
    const analysis: AnalyzeResponse = {
      ...EMPTY,
      observed: [
        { id: 'T1', name: 'One', parent: null, tactic_orders: [2], platforms: [], description: '' },
        { id: 'T2', name: 'Two', parent: null, tactic_orders: [8, 4], platforms: [], description: '' },
      ],
      next_steps: [
        { technique_id: 'T3', name: 'RDP', probability: 0.43, lift: 2, phase: 'next', tactic_orders: [10], supporting_patterns: [], description: '', explanation: [] },
      ],
      mitigations: [{ id: 'M1026', name: 'Privileged Account Management', description: '', coverage: 1, covered_techniques: [], explanation: '', apply: [] }],
    }
    expect(summarize(analysis)).toEqual([
      { label: 'Most likely next step', value: 'RDP (43%)', id: 'T3', kind: 'next' },
      { label: 'Top defence point', value: 'Privileged Account Management', id: 'M1026', kind: 'defence' },
    ])
  })

  it('leaves out what is missing', () => {
    expect(summarize(EMPTY)).toEqual([])
  })
})
