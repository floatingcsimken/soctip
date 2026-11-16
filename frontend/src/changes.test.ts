import { describe, expect, it } from 'vitest'

import { describeChange, diffAnalysis, freshIds, type AnalysisInput, type Shown } from './changes'
import type { AnalyzeResponse, Candidate } from './types'

const EMPTY: AnalyzeResponse = { observed: [], similar_patterns: [], next_steps: [], missed_steps: [], mitigations: [] }

function candidate(id: string, phase: 'next' | 'missed'): Candidate {
  return { technique_id: id, name: id, probability: 0.1, lift: 1, phase, tactic_orders: [], supporting_patterns: [], description: '', explanation: [] }
}

function input(ids: string[], environment: string[] = [], confidence = 1): AnalysisInput {
  return { observed: ids.map((id) => ({ technique_id: id, confidence })), environment }
}

const BEFORE: Shown = {
  input: input(['T1566.001', 'T1204.002'], ['windows-workstations']),
  result: { ...EMPTY, next_steps: [candidate('T1105', 'next')], missed_steps: [candidate('T1059.005', 'missed')] },
}

describe('diffAnalysis', () => {
  it('marks the first analysis and highlights nothing', () => {
    const change = diffAnalysis(null, BEFORE.input, BEFORE.result)
    expect(change.first).toBe(true)
    expect(freshIds(change).size).toBe(0)
    expect(describeChange(change, 2)).toBe('Elemzés kész: 2 megfigyelt technika.')
  })

  it('finds the added technique and the new candidates of both lists', () => {
    const result = {
      ...EMPTY,
      next_steps: [candidate('T1105', 'next'), candidate('T1082', 'next')],
      missed_steps: [candidate('T1059.005', 'missed'), candidate('T1059.003', 'missed')],
    }
    const change = diffAnalysis(BEFORE, input(['T1566.001', 'T1204.002', 'T1059.001'], ['windows-workstations']), result)
    expect(change.added).toEqual(['T1059.001'])
    expect(change.removed).toEqual([])
    expect(change.newCandidates).toEqual(['T1082', 'T1059.003'])
    expect([...freshIds(change)]).toEqual(['T1059.001', 'T1082', 'T1059.003'])
    expect(describeChange(change, 3)).toBe('Frissítve: + T1059.001 hozzáadva · 2 új jelölt a rangsorban.')
  })

  it('counts a candidate that moved to the other list as new there', () => {
    const result = { ...EMPTY, next_steps: [candidate('T1059.005', 'next')], missed_steps: [] }
    expect(diffAnalysis(BEFORE, BEFORE.input, result).newCandidates).toEqual(['T1059.005'])
  })

  it('reports removal, confidence and environment changes', () => {
    const change = diffAnalysis(BEFORE, input(['T1566.001'], [], 0.5), BEFORE.result)
    expect(change.removed).toEqual(['T1204.002'])
    expect(change.confidenceChanged).toBe(true)
    expect(change.environmentChanged).toBe(true)
    expect(describeChange(change, 1)).toBe(
      'Frissítve: – T1204.002 eltávolítva · bizonyosság módosítva · a környezet módosult · a rangsor újraszámolva, új jelölt nincs.',
    )
  })

  it('sees no change in an unchanged input, whatever the order', () => {
    const reordered = input(['T1204.002', 'T1566.001'], ['windows-workstations'])
    const change = diffAnalysis(BEFORE, reordered, BEFORE.result)
    expect(change).toMatchObject({ added: [], removed: [], confidenceChanged: false, environmentChanged: false, newCandidates: [] })
    expect(freshIds(change).size).toBe(0)
  })

  it('summarises many IDs as a count', () => {
    const change = diffAnalysis(BEFORE, input(['T1566.001', 'T1204.002', 'T1', 'T2', 'T3', 'T4'], ['windows-workstations']), BEFORE.result)
    expect(describeChange(change, 6)).toContain('+ 4 technika hozzáadva')
  })
})
