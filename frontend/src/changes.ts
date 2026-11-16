import type { AnalyzeResponse } from './types'

/** What an analysis was computed from. */
export interface AnalysisInput {
  observed: { technique_id: string; confidence: number }[]
  environment: string[]
}

/** How the latest analysis differs from the one shown before it. */
export interface AnalysisChange {
  /** No analysis was shown before (or the list had been emptied). */
  first: boolean
  added: string[]
  removed: string[]
  confidenceChanged: boolean
  environmentChanged: boolean
  /** Candidates (next or missed) that were not in the same list before. */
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
      environmentChanged: false,
      newCandidates: [],
    }
  }
  const before = new Map(previous.input.observed.map((o) => [o.technique_id, o.confidence]))
  const now = new Map(input.observed.map((o) => [o.technique_id, o.confidence]))
  const added = [...now.keys()].filter((id) => !before.has(id))
  const removed = [...before.keys()].filter((id) => !now.has(id))
  const confidenceChanged = [...now].some(([id, c]) => before.has(id) && before.get(id) !== c)
  const environmentChanged = !sameSet(previous.input.environment, input.environment)

  const newIn = (old: { technique_id: string }[], current: { technique_id: string }[]) => {
    const seen = new Set(old.map((c) => c.technique_id))
    return current.map((c) => c.technique_id).filter((id) => !seen.has(id))
  }
  const newCandidates = [
    ...newIn(previous.result.next_steps, result.next_steps),
    ...newIn(previous.result.missed_steps, result.missed_steps),
  ]
  return { first: false, added, removed, confidenceChanged, environmentChanged, newCandidates }
}

/** Technique IDs to highlight in the results: the newly observed ones and the new candidates. */
export function freshIds(change: AnalysisChange | null): Set<string> {
  if (!change || change.first) return new Set()
  return new Set([...change.added, ...change.newCandidates])
}

/** One line for the status bar, e.g. "Frissítve: + T1059.005 hozzáadva · 2 új jelölt a rangsorban". */
export function describeChange(change: AnalysisChange, observedCount: number): string {
  if (change.first) return `Elemzés kész: ${observedCount} megfigyelt technika.`
  const parts: string[] = []
  if (change.added.length > 0) parts.push(`+ ${listIds(change.added)} hozzáadva`)
  if (change.removed.length > 0) parts.push(`– ${listIds(change.removed)} eltávolítva`)
  if (change.confidenceChanged) parts.push('bizonyosság módosítva')
  if (change.environmentChanged) parts.push('a környezet módosult')
  parts.push(
    change.newCandidates.length > 0
      ? `${change.newCandidates.length} új jelölt a rangsorban`
      : 'a rangsor újraszámolva, új jelölt nincs',
  )
  return `Frissítve: ${parts.join(' · ')}.`
}

function listIds(ids: string[]): string {
  return ids.length <= MAX_LISTED ? ids.join(', ') : `${ids.length} technika`
}

function sameSet(a: string[], b: string[]): boolean {
  const set = new Set(a)
  return a.length === b.length && b.every((x) => set.has(x))
}
