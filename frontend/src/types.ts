// Mirrors backend/app/api/schemas.py – keep the two in sync.

export interface PatternRef {
  id: string
  name: string
}

export interface Technique {
  id: string
  name: string
  parent: string | null
  tactic_orders: number[]
  platforms: string[]
}

export interface ExtractedTechnique {
  technique_id: string
  name: string
  confidence: number
  reason: string
  source: 'llm' | 'search'
}

export interface ExtractResponse {
  techniques: ExtractedTechnique[]
  suggestions: ExtractedTechnique[]
  llm_used: boolean
  behaviors: string[]
  translation: string
}

export interface Candidate {
  technique_id: string
  name: string
  probability: number
  lift: number
  phase: 'next' | 'missed'
  tactic_orders: number[]
  supporting_patterns: PatternRef[]
}

export interface SimilarPattern {
  id: string
  name: string
  kind: string
  similarity: number
  shared_techniques: string[]
}

export interface MitigationScore {
  id: string
  name: string
  description: string
  coverage: number
  covered_techniques: string[]
}

export interface AnalyzeResponse {
  observed: Technique[]
  similar_patterns: SimilarPattern[]
  next_steps: Candidate[]
  missed_steps: Candidate[]
  mitigations: MitigationScore[]
}

export interface ExplainResponse {
  summary: string
  next_steps: { technique_id: string; name: string; why: string }[]
  actions: { mitigation_id: string; name: string; action: string }[]
  caveats: string
  context: string
  dropped_items: number
}

export interface Tactic {
  id: string
  name: string
  order: number
}

/** A technique the analyst works with: from extraction, a suggestion or added by hand. */
export interface Observed {
  technique_id: string
  name: string
  confidence: number
  source: 'llm' | 'search' | 'manual'
  reason?: string
}
