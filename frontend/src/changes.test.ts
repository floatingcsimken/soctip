import { describe, expect, it } from 'vitest'

import { describeChange, diffAnalysis, freshIds, type AnalysisInput, type Shown } from './changes'
import type { AnalyzeResponse, Candidate } from './types'

const EMPTY: AnalyzeResponse = { observed: [], next_steps: [], missed_steps: [], mitigations: [] }

function candidate(id: string, phase: 'next' | 'missed'): Candidate {
  return { technique_id: id, name: id, probability: 0.1, lift: 1, phase, tactic_orders: [], supporting_patterns: [], description: '', explanation: [] }
}

function input(ids: string[], confidence = 1): AnalysisInput {
  return { observed: ids.map((id) => ({ technique_id: id, confidence })) }
}

const BEFORE: Shown = {
  input: input(['T1566.001', 'T1204.002']),
  result: { ...EMPTY, next_steps: [candidate('T1105', 'next')], missed_steps: [candidate('T1059.005', 'missed')] },
}

describe('diffAnalysis', () => {
  it('marks the first analysis and highlights nothing', () => {
    const change = diffAnalysis(null, BEFORE.input, BEFORE.result)
    expect(change.first).toBe(true)
    expect(freshIds(change).size).toBe(0)
    expect(describeChange(change, 2)).toBe('Analysis done: 2 observed techniques.')
  })

  it('finds the added technique and the new candidates of both lists', () => {
    const result = {
      ...EMPTY,
      next_steps: [candidate('T1105', 'next'), candidate('T1082', 'next')],
      missed_steps: [candidate('T1059.005', 'missed'), candidate('T1059.003', 'missed')],
    }
    const change = diffAnalysis(BEFORE, input(['T1566.001', 'T1204.002', 'T1059.001']), result)
    expect(change.added).toEqual(['T1059.001'])
    expect(change.removed).toEqual([])
    expect(change.newCandidates).toEqual(['T1082', 'T1059.003'])
    expect([...freshIds(change)]).toEqual(['T1059.001', 'T1082', 'T1059.003'])
    expect(describeChange(change, 3)).toBe('Updated: + T1059.001 added · 2 new candidates in the ranking.')
  })

  it('counts a candidate that moved to the other list as new there', () => {
    const result = { ...EMPTY, next_steps: [candidate('T1059.005', 'next')], missed_steps: [] }
    expect(diffAnalysis(BEFORE, BEFORE.input, result).newCandidates).toEqual(['T1059.005'])
  })

  it('counts only the missed steps the graph shows', () => {
    const missed = ['M1', 'M2', 'M3', 'M4', 'M5', 'M6'].map((id) => candidate(id, 'missed'))
    const before = { ...BEFORE, result: { ...EMPTY, missed_steps: missed.slice(0, 5) } }
    const hidden = { ...EMPTY, missed_steps: [...missed.slice(0, 5), candidate('M_NEW', 'missed')] }
    expect(diffAnalysis(before, before.input, hidden).newCandidates).toEqual([]) // 6th: not drawn
    const shown = { ...EMPTY, missed_steps: [candidate('M_NEW', 'missed'), ...missed.slice(0, 5)] }
    expect(diffAnalysis(before, before.input, shown).newCandidates).toEqual(['M_NEW'])
  })

  it('reports removal and confidence changes', () => {
    const change = diffAnalysis(BEFORE, input(['T1566.001'], 0.5), BEFORE.result)
    expect(change.removed).toEqual(['T1204.002'])
    expect(change.confidenceChanged).toBe(true)
    expect(describeChange(change, 1)).toBe(
      'Updated: – T1204.002 removed · confidence changed · ranking recomputed, no new candidates.',
    )
  })

  it('sees no change in an unchanged input, whatever the order', () => {
    const reordered = input(['T1204.002', 'T1566.001'])
    const change = diffAnalysis(BEFORE, reordered, BEFORE.result)
    expect(change).toMatchObject({ added: [], removed: [], confidenceChanged: false, newCandidates: [] })
    expect(freshIds(change).size).toBe(0)
  })

  it('summarises many IDs as a count', () => {
    const change = diffAnalysis(BEFORE, input(['T1566.001', 'T1204.002', 'T1', 'T2', 'T3', 'T4']), BEFORE.result)
    expect(describeChange(change, 6)).toContain('+ 4 techniques added')
  })
})
