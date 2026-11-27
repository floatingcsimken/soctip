import { useEffect, useRef, useState } from 'react'

import { api } from './api'
import { diffAnalysis, type AnalysisChange, type AnalysisInput, type Shown } from './changes'
import type { AnalyzeResponse, Observed } from './types'

const ANALYZE_DEBOUNCE_MS = 300

export interface Analysis {
  result: AnalyzeResponse | null
  loading: boolean
  error: string | null
  /** What changed since the analysis shown before (null: nothing to report). */
  change: AnalysisChange | null
}

/**
 * The analysis of the observed techniques, rerun on every edit: it takes milliseconds.
 * An emptied list shows no stale result, and its next result is a first analysis again.
 */
export function useAnalysis(observed: Observed[]): Analysis {
  const [result, setResult] = useState<AnalyzeResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // Without the change an edit would leave no visible trace: the rerun is that fast
  const [change, setChange] = useState<AnalysisChange | null>(null)
  const shown = useRef<Shown | null>(null)

  useEffect(() => {
    if (observed.length === 0) {
      shown.current = null
      return
    }
    const controller = new AbortController()
    const timer = setTimeout(() => {
      setLoading(true)
      const input: AnalysisInput = {
        observed: observed.map((o) => ({ technique_id: o.technique_id, confidence: o.confidence })),
      }
      api
        .analyze(input.observed, controller.signal)
        .then((next) => {
          setChange(diffAnalysis(shown.current, input, next))
          shown.current = { input, result: next }
          setResult(next)
          setError(null)
        })
        .catch((e) => {
          if (!(e instanceof DOMException && e.name === 'AbortError')) {
            setError(`The analysis failed: ${e instanceof Error ? e.message : String(e)}`)
          }
        })
        .finally(() => setLoading(false))
    }, ANALYZE_DEBOUNCE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [observed])

  const empty = observed.length === 0
  return { result: empty ? null : result, loading, error: empty ? null : error, change }
}
