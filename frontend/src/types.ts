// Mirrors backend/app/api/schemas.py – keep the two in sync.

export interface PatternRef {
  id: string
  name: string
  /** The report that says it used the technique, else its ATT&CK page ("" if none). */
  url: string
  /** The title of that report ("" for the ATT&CK page). */
  source: string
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
  unknown_tags: string[]
  /** Concrete values of the text (IP, domain, hash, ...), as written in it. */
  indicators: Indicator[]
}

export type IndicatorKind = 'url' | 'email' | 'ip' | 'hash' | 'path' | 'account' | 'file' | 'domain' | 'host'

export interface Indicator {
  kind: IndicatorKind
  value: string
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
  /** English points for the analyst: why this step, and why here. */
  explanation: string[]
}

/** How to apply a mitigation against one likely step: ATT&CK data and the ranking only. */
export interface ApplyStep {
  technique_id: string
  name: string
  /** ATT&CK's own text for this mitigation and technique; empty when there is none. */
  guidance: string
}

export interface MitigationScore {
  id: string
  name: string
  description: string
  coverage: number
  /** Most probable first. */
  covered_techniques: string[]
  /** English points for the analyst: what it can still prevent, what to check. */
  explanation: string[]
  /** The most probable covered steps, how to apply the mitigation against each. */
  apply: ApplyStep[]
}

export interface AnalyzeResponse {
  observed: Technique[]
  next_steps: Candidate[]
  missed_steps: Candidate[]
  mitigations: MitigationScore[]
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
  source: 'llm' | 'search' | 'tag'
  explanation?: string[]
}

/** /api/health: "ok" once the backend is ready; while it loads, the index build's progress. */
export interface Health {
  status: 'ok' | 'loading' | 'error'
  stage?: 'data' | 'index'
  done?: number
  total?: number
  eta_seconds?: number | null
  error?: string
}
