import { describe, expect, it } from 'vitest'

import { attackUrl, buildGraph } from './graph'
import type { AnalyzeResponse, Candidate } from './types'

const candidate = (id: string, orders: number[], probability: number, phase: 'next' | 'missed'): Candidate => ({
  technique_id: id,
  name: id,
  probability,
  lift: 1,
  phase,
  tactic_orders: orders,
  supporting_patterns: [],
})

const ANALYSIS: AnalyzeResponse = {
  observed: [{ id: 'T1', name: 'Observed', parent: null, tactic_orders: [8], platforms: [] }],
  similar_patterns: [],
  next_steps: [candidate('N1', [6, 10], 0.6, 'next'), candidate('N2', [10], 0.4, 'next')],
  missed_steps: [candidate('M_STEP', [2, 4], 0.3, 'missed')],
  mitigations: [
    { id: 'M1', name: 'Blocks both', description: '', coverage: 1, covered_techniques: ['N1', 'N2'] },
    { id: 'M2', name: 'Blocks two', description: '', coverage: 0.7, covered_techniques: ['N2', 'M_STEP'] },
    { id: 'M3', name: 'Blocks hidden', description: '', coverage: 0.1, covered_techniques: ['X'] },
  ],
}
const TACTICS = [
  { id: 'TA4', name: 'Stealth', order: 4 },
  { id: 'TA8', name: 'Credential Access', order: 8 },
  { id: 'TA10', name: 'Lateral Movement', order: 10 },
]

describe('buildGraph', () => {
  const { nodes, edges } = buildGraph(ANALYSIS, TACTICS, { next: 8, missed: 5, mitigations: 3, critical: 1 })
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

  it('connects mitigations to the shown steps they block and flags the critical ones', () => {
    expect(edges.map((e) => e.id).sort()).toEqual(['M1->N1', 'M1->N2', 'M2->M_STEP', 'M2->N2'])
    expect(node('M1').critical).toBe(true)
    expect(node('M2').critical).toBe(false)
    expect(node('M1').y).toBeGreaterThan(node('N2').y)
  })

  it('keeps mitigation labels apart', () => {
    const xs = nodes.filter((n) => n.kind === 'mitigation').map((n) => n.x)
    for (let i = 1; i < xs.length; i++) expect(xs[i] - xs[i - 1]).toBeGreaterThanOrEqual(170)
  })
})

describe('attackUrl', () => {
  it('links techniques, sub-techniques and mitigations', () => {
    expect(attackUrl('T1059.001')).toBe('https://attack.mitre.org/techniques/T1059/001/')
    expect(attackUrl('T1105')).toBe('https://attack.mitre.org/techniques/T1105/')
    expect(attackUrl('M1026')).toBe('https://attack.mitre.org/mitigations/M1026/')
  })
})
