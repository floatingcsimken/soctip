import { DEFAULT_LIMITS } from './graph'
import type { AnalyzeResponse } from './types'

/** What an analysis was computed from. */
export interface AnalysisInput {
  observed: { technique_id: string; confidence: number }[]
}

/** How the latest analysis differs from the one shown before it. */
export interface AnalysisChange {
  /** No analysis was shown before (or the list had been emptied). */
  first: boolean
  added: string[]
  removed: string[]
  confidenceChanged: boolean
  /** Shown candidates (next or missed) that were not shown in the same list before. */
  newCandidates: string[]
}

export interface Shown {
  input: AnalysisInput
  result: AnalyzeResponse
}

const MAX_LISTED = 3

export function diffAnalysis(previous: Shown | null, input: AnalysisInput, result: AnalyzeResponse): AnalysisChange {
  if (!previous) {
    return {
      first: true,
      added: [],
      removed: [],
      confidenceChanged: false,
      newCandidates: [],
    }
  }
  const before = new Map(previous.input.observed.map((o) => [o.technique_id, o.confidence]))
  const now = new Map(input.observed.map((o) => [o.technique_id, o.confidence]))
  const added = [...now.keys()].filter((id) => !before.has(id))
  const removed = [...before.keys()].filter((id) => !now.has(id))
  const confidenceChanged = [...now].some(([id, c]) => before.has(id) && before.get(id) !== c)

  const newIn = (old: { technique_id: string }[], current: { technique_id: string }[]) => {
    const seen = new Set(old.map((c) => c.technique_id))
    return current.map((c) => c.technique_id).filter((id) => !seen.has(id))
  }
  // Only what the analyst can see: every next step is in the table, but only the top
  // missed steps are drawn in the graph; a change further down is not news to anyone
  const missed = (r: AnalyzeResponse) => r.missed_steps.slice(0, DEFAULT_LIMITS.missed)
  const newCandidates = [
    ...newIn(previous.result.next_steps, result.next_steps),
    ...newIn(missed(previous.result), missed(result)),
  ]
  return { first: false, added, removed, confidenceChanged, newCandidates }
}

/** Technique IDs to highlight in the results: the newly observed ones and the new candidates. */
export function freshIds(change: AnalysisChange | null): Set<string> {
  if (!change || change.first) return new Set()
  return new Set([...change.added, ...change.newCandidates])
}

/** One line for the status bar, e.g. "Updated: + T1059.005 added · 2 new candidates in the ranking". */
export function describeChange(change: AnalysisChange, observedCount: number): string {
  if (change.first) return `Analysis done: ${observedCount} observed ${observedCount === 1 ? 'technique' : 'techniques'}.`
  const parts: string[] = []
  if (change.added.length > 0) parts.push(`+ ${listIds(change.added)} added`)
  if (change.removed.length > 0) parts.push(`– ${listIds(change.removed)} removed`)
  if (change.confidenceChanged) parts.push('confidence changed')
  parts.push(
    change.newCandidates.length > 0
      ? `${change.newCandidates.length} new ${change.newCandidates.length === 1 ? 'candidate' : 'candidates'} in the ranking`
      : 'ranking recomputed, no new candidates',
  )
  return `Updated: ${parts.join(' · ')}.`
}

function listIds(ids: string[]): string {
  return ids.length <= MAX_LISTED ? ids.join(', ') : `${ids.length} techniques`
}
