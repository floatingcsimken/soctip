import { useEffect, useRef, useState } from 'react'

import { api } from './api'
import { diffAnalysis, type AnalysisChange, type AnalysisInput, type Shown } from './changes'
import { IncidentInput } from './components/IncidentInput'
import { ObservedList } from './components/ObservedList'
import { Results } from './components/Results'
import { IncidentValues } from './incidentValues'
import { mergeIndicators } from './indicators'
import { addObserved, fromExtracted } from './observed'
import type { AnalyzeResponse, ExtractResponse, ExtractedTechnique, Indicator, Observed, Tactic } from './types'
import type { ExtractionNotes } from './components/ObservedList'

const ANALYZE_DEBOUNCE_MS = 300

const NO_NOTES: ExtractionNotes = { truncated: false, unknownTags: [], language: null }

export default function App() {
  const [observed, setObserved] = useState<Observed[]>([])
  const [suggestions, setSuggestions] = useState<ExtractedTechnique[]>([])
  const [behaviors, setBehaviors] = useState<string[]>([])
  const [llmUsed, setLlmUsed] = useState<boolean | null>(null)
  const [translation, setTranslation] = useState('')
  // Concrete values of every extraction of this incident (IP, domain, hash, ...)
  const [indicators, setIndicators] = useState<Indicator[]>([])
  const [notes, setNotes] = useState<ExtractionNotes>(NO_NOTES)
  const [tactics, setTactics] = useState<Tactic[]>([])
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisError, setAnalysisError] = useState<string | null>(null)
  // What changed since the analysis shown before: the rerun takes milliseconds, so without
  // this an edit would leave no visible trace
  const [change, setChange] = useState<AnalysisChange | null>(null)
  const shown = useRef<Shown | null>(null)
  // A new incident remounts the input and the result sections, so that their own state
  // (text, tags, a running extraction, pages, open rows, the selected node) starts over too
  const [session, setSession] = useState(0)
  const [hasInput, setHasInput] = useState(false)

  useEffect(() => {
    api.tactics().then(setTactics).catch(() => setTactics([]))
  }, [])

  // The analysis takes milliseconds, so it reruns automatically on every edit
  useEffect(() => {
    if (observed.length === 0) {
      // An emptied list starts over: the next result is a first analysis again (the old
      // change is not shown meanwhile, as there is no result without observed techniques)
      shown.current = null
      return
    }
    const controller = new AbortController()
    const timer = setTimeout(() => {
      setAnalyzing(true)
      const input: AnalysisInput = {
        observed: observed.map((o) => ({ technique_id: o.technique_id, confidence: o.confidence })),
      }
      api
        .analyze(input.observed, controller.signal)
        .then((result) => {
          setChange(diffAnalysis(shown.current, input, result))
          shown.current = { input, result }
          setAnalysis(result)
          setAnalysisError(null)
        })
        .catch((e) => {
          if (!(e instanceof DOMException && e.name === 'AbortError')) {
            setAnalysisError(`The analysis failed: ${e instanceof Error ? e.message : String(e)}`)
          }
        })
        .finally(() => setAnalyzing(false))
    }, ANALYZE_DEBOUNCE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [observed])

  function handleExtracted(result: ExtractResponse) {
    setObserved((current) => addObserved(current, result.techniques.map(fromExtracted)))
    setSuggestions(result.suggestions)
    setBehaviors(result.behaviors)
    setTranslation(result.translation)
    setIndicators((current) => mergeIndicators(current, result.indicators))
    setLlmUsed(result.llm_used)
    setNotes({
      truncated: result.truncated,
      unknownTags: result.unknown_tags,
      language: result.language,
    })
  }

  function newIncident() {
    const work = hasInput || observed.length > 0
    if (work && !window.confirm('Start a new incident? The current input and results will be cleared.')) return
    reset()
  }

  // Once a model has extracted from this incident, another model may not add to its results:
  // the switch starts a new incident. Before that, the typed text simply stays.
  function changeModel(): boolean {
    const extracted = observed.length > 0 || suggestions.length > 0 || behaviors.length > 0
    if (!extracted) return true
    if (!window.confirm('Switching the model starts a new incident: the current input and results will be cleared.'))
      return false
    reset()
    return true
  }

  function reset() {
    setObserved([])
    setSuggestions([])
    setBehaviors([])
    setTranslation('')
    setIndicators([])
    setLlmUsed(null)
    setNotes(NO_NOTES)
    setAnalysis(null)
    setAnalysisError(null)
    setChange(null)
    shown.current = null
    setHasInput(false)
    setSession((s) => s + 1) // also stops a running extraction (the input unmounts)
  }

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">
          <svg className="brand-mark" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 2 4 5v6c0 5 3.4 9.4 8 11 4.6-1.6 8-6 8-11V5l-8-3Z" />
            <path className="brand-check" d="m8.5 12 2.5 2.5 4.5-5" />
          </svg>
          <div>
            <h1>SOC TIP</h1>
            <p className="muted small">
              Incident analysis based on MITRE ATT&amp;CK: what may have happened, what may come next, and where to
              defend.
            </p>
          </div>
        </div>
        <button type="button" className="secondary" onClick={newIncident}>
          New incident
        </button>
      </header>
      {/* One column, in the order of the work: every input step comes before the
          results, so the analyst goes through all of them on the way down */}
      <main className="layout" key={session}>
        <IncidentInput
          tactics={tactics}
          onExtracted={handleExtracted}
          onModelChange={changeModel}
          onInputChange={setHasInput}
        />
        <ObservedList
          observed={observed}
          suggestions={suggestions}
          behaviors={behaviors}
          translation={translation}
          indicators={indicators}
          llmUsed={llmUsed}
          notes={notes}
          onChange={setObserved}
        />
        {/* An emptied list shows no stale result from before */}
        <IncidentValues.Provider value={{ indicators, tactics }}>
          <Results
            result={observed.length > 0 ? analysis : null}
            tactics={tactics}
            loading={analyzing}
            error={observed.length > 0 ? analysisError : null}
            change={change}
          />
        </IncidentValues.Provider>
      </main>
    </div>
  )
}
