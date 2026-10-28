import { describe, expect, it } from 'vitest'

import { summarize } from './summary'
import type { AnalyzeResponse } from './types'

const EMPTY: AnalyzeResponse = { observed: [], similar_patterns: [], next_steps: [], missed_steps: [], mitigations: [] }

describe('summarize', () => {
  it('lists the current phase, the top steps and the top mitigation', () => {
    const analysis: AnalyzeResponse = {
      ...EMPTY,
      observed: [
        { id: 'T1', name: 'One', parent: null, tactic_orders: [2], platforms: [], description: '' },
        { id: 'T2', name: 'Two', parent: null, tactic_orders: [8, 4], platforms: [], description: '' },
      ],
      next_steps: [
        { technique_id: 'T3', name: 'RDP', probability: 0.43, lift: 2, phase: 'next', tactic_orders: [10], supporting_patterns: [], description: '', explanation: [] },
      ],
      mitigations: [{ id: 'M1026', name: 'Privileged Account Management', description: '', coverage: 1, covered_techniques: [] }],
    }
    const tactics = [
      { id: 'TA2', name: 'Execution', order: 2 },
      { id: 'TA8', name: 'Credential Access', order: 8 },
    ]
    expect(summarize(analysis, tactics)).toEqual([
      { label: 'Jelenlegi fázis', value: 'Credential Access' },
      { label: 'Legvalószínűbb következő lépés', value: 'RDP (43%)', id: 'T3' },
      { label: 'Legfontosabb védekezési pont', value: 'Privileged Account Management', id: 'M1026' },
    ])
  })

  it('leaves out what is missing', () => {
    expect(summarize(EMPTY, [])).toEqual([])
  })
})
