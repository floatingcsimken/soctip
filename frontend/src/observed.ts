import type { ExtractedTechnique, Observed } from './types'

export function fromExtracted(technique: ExtractedTechnique): Observed {
  return {
    technique_id: technique.technique_id,
    name: technique.name,
    confidence: technique.confidence,
    source: technique.source,
    explanation: technique.explanation,
  }
}

/** Add techniques; one already in the list keeps its entry (the analyst may have edited it). */
export function addObserved(list: Observed[], additions: Observed[]): Observed[] {
  const present = new Set(list.map((o) => o.technique_id))
  const fresh = additions.filter((o) => {
    if (present.has(o.technique_id)) return false
    present.add(o.technique_id)
    return true
  })
  return [...list, ...fresh]
}

export function setConfidence(list: Observed[], techniqueId: string, confidence: number): Observed[] {
  const clamped = Math.min(1, Math.max(0.05, confidence))
  return list.map((o) => (o.technique_id === techniqueId ? { ...o, confidence: clamped } : o))
}

export function removeObserved(list: Observed[], techniqueId: string): Observed[] {
  return list.filter((o) => o.technique_id !== techniqueId)
}
