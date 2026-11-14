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
  /** The ATT&CK text, paragraphs separated by blank lines. */
  description: string
}

export interface ExtractedTechnique {
  technique_id: string
  name: string
  confidence: number
  reason: string
  source: 'llm' | 'search' | 'tag'
  /** English sentences: why it was recognised or suggested. */
  explanation: string[]
}

export interface ExtractResponse {
  techniques: ExtractedTechnique[]
  suggestions: ExtractedTechnique[]
  /** null: there was no text, only tags. */
  llm_used: boolean | null
  behaviors: string[]
  /** Hungarian text only: English text is not translated. */
  translation: string
  /** Detected language of the text; decides the path. null: there was no text. */
  language: 'hu' | 'en' | null
  truncated: boolean
  tactic_tags: string[]
  unknown_tags: string[]
}

export type ExtractStage = 'decompose' | 'search' | 'select'

/** One line of /api/extract/stream. */
export interface ExtractEvent {
  stage?: ExtractStage
  result?: ExtractResponse
  error?: string
}

export interface Candidate {
  technique_id: string
  name: string
  probability: number
  lift: number
  phase: 'next' | 'missed'
  tactic_orders: number[]
  supporting_patterns: PatternRef[]
  description: string
  /** English sentences: why this probability and this phase. */
  explanation: string[]
}

export interface SimilarPattern {
  id: string
  name: string
  kind: string
  similarity: number
  shared_techniques: string[]
  /** English sentences: why this known attacker counts as similar. */
  explanation: string[]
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

/** A product or system of the analyst's environment (GET /api/environments). */
export interface EnvironmentItem {
  id: string
  label: string
  group: string
  /** The ATT&CK platforms it stands for. */
  platforms: string[]
}

/** A chat model for the extraction (GET /api/models). */
export interface ModelOption {
  /** "local" or "<provider>:<model>". */
  id: string
  label: string
  /** The incident text is sent to the provider. */
  cloud: boolean
  available: boolean
  /** Why it is not available. */
  reason: string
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
  source: 'llm' | 'search' | 'tag' | 'manual'
  explanation?: string[]
}
