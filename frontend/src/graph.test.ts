import { describe, expect, it } from 'vitest'

import { buildGraph, nextSelection } from './graph'
import type { AnalyzeResponse, Candidate } from './types'

const candidate = (id: string, orders: number[], probability: number, phase: 'next' | 'missed'): Candidate => ({
  technique_id: id,
  name: id,
  probability,
  lift: 1,
  phase,
  tactic_orders: orders,
  supporting_patterns: [],
  description: '',
  explanation: '',
})

const ANALYSIS: AnalyzeResponse = {
  observed: [{ id: 'T1', name: 'Observed', parent: null, tactic_orders: [8], platforms: [], description: '' }],
  next_steps: [candidate('N1', [6, 10], 0.6, 'next'), candidate('N2', [10], 0.4, 'next')],
  missed_steps: [candidate('M_STEP', [2, 4], 0.3, 'missed')],
  mitigations: [
    { id: 'M1', name: 'Blocks both', description: '', coverage: 1, covered_techniques: ['N1', 'N2'], explanation: '', apply: [] },
  ],
}
const TACTICS = [
  { id: 'TA4', name: 'Stealth', order: 4 },
  { id: 'TA8', name: 'Credential Access', order: 8 },
  { id: 'TA10', name: 'Lateral Movement', order: 10 },
]

describe('buildGraph', () => {
  const nodes = buildGraph(ANALYSIS, TACTICS, { next: 8, missed: 5 })
  const node = (id: string) => nodes.find((n) => n.id === id)!

  it('creates columns only for occurring tactics, in kill-chain order', () => {
    expect(nodes.filter((n) => n.kind === 'tactic').map((n) => n.label)).toEqual([
      'Stealth',
      'Credential Access',
      'Lateral Movement',
    ])
  })

  it('places steps relative to the current tactic', () => {
    expect(node('N1').x).toBe(node('tactic-10').x) // first tactic at or after 8
    expect(node('M_STEP').x).toBe(node('tactic-4').x) // last tactic before 8
    expect(node('N2').y).toBeGreaterThan(node('N1').y) // stacked in the same column
  })

  it('shows the steps, not the mitigations', () => {
    expect(nodes.map((n) => n.id)).not.toContain('M1')
    expect(nodes.find((n) => n.id === 'M_STEP')?.kind).toBe('missed') // missed steps stay, marked
  })
})

describe('selecting a node', () => {
  it('opens the clicked node, closes it on a second click or a click on the background', () => {
    expect(nextSelection(null, 'T1')).toBe('T1')
    expect(nextSelection('T1', 'T1')).toBeNull()
    expect(nextSelection(null, 'T1')).toBe('T1') // a third click opens it again
    expect(nextSelection('T1', 'T2')).toBe('T2')
    expect(nextSelection('T1', null)).toBeNull()
    expect(nextSelection(null, null)).toBeNull()
  })
})
