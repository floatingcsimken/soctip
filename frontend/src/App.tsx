import { useEffect, useRef, useState } from 'react'

import { api } from './api'
import { diffAnalysis, type AnalysisChange, type AnalysisInput, type Shown } from './changes'
import { EnvironmentPicker } from './components/EnvironmentPicker'
import { IncidentInput } from './components/IncidentInput'
import { ObservedList } from './components/ObservedList'
import { Results } from './components/Results'
import { knownSelection, loadEnvironment, saveEnvironment } from './environment'
import { addObserved, fromExtracted } from './observed'
import type {
  AnalyzeResponse,
  EnvironmentItem,
  ExtractResponse,
  ExtractedTechnique,
  Observed,
  Tactic,
} from './types'
import type { ExtractionNotes } from './components/ObservedList'

const ANALYZE_DEBOUNCE_MS = 300

export default function App() {
  const [observed, setObserved] = useState<Observed[]>([])
  const [suggestions, setSuggestions] = useState<ExtractedTechnique[]>([])
  const [behaviors, setBehaviors] = useState<string[]>([])
  const [llmUsed, setLlmUsed] = useState<boolean | null>(null)
  const [translation, setTranslation] = useState('')
  const [notes, setNotes] = useState<ExtractionNotes>({
    truncated: false,
    tacticTags: [],
    unknownTags: [],
    language: null,
  })
  const [environmentItems, setEnvironmentItems] = useState<EnvironmentItem[]>([])
  const [tactics, setTactics] = useState<Tactic[]>([])
  const [environment, setEnvironment] = useState<string[]>([])
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisError, setAnalysisError] = useState<string | null>(null)
  // What changed since the analysis shown before: the rerun takes milliseconds, so without
  // this an edit would leave no visible trace
  const [change, setChange] = useState<AnalysisChange | null>(null)
  const shown = useRef<Shown | null>(null)

  useEffect(() => {
    api
      .environments()
      .then((items) => {
        setEnvironmentItems(items)
        setEnvironment(knownSelection(items, loadEnvironment()))
      })
      .catch(() => setEnvironmentItems([]))
    api.tactics().then(setTactics).catch(() => setTactics([]))
  }, [])

  function chooseEnvironment(selected: string[]) {
    setEnvironment(selected)
    saveEnvironment(selected)
    // The suggestions were searched for the old environment and may include techniques
    // of platforms now excluded: the next extraction brings new ones
    setSuggestions([])
  }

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
        environment,
      }
      api
        .analyze(input.observed, input.environment, controller.signal)
        .then((result) => {
          setChange(diffAnalysis(shown.current, input, result))
          shown.current = { input, result }
          setAnalysis(result)
          setAnalysisError(null)
        })
        .catch((e) => {
          if (!(e instanceof DOMException && e.name === 'AbortError')) {
            setAnalysisError(`Az elemzés nem sikerült: ${e instanceof Error ? e.message : String(e)}`)
          }
        })
        .finally(() => setAnalyzing(false))
    }, ANALYZE_DEBOUNCE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [observed, environment])

  function handleExtracted(result: ExtractResponse) {
    setObserved((current) => addObserved(current, result.techniques.map(fromExtracted)))
    setSuggestions(result.suggestions)
    setBehaviors(result.behaviors)
    setTranslation(result.translation)
    setLlmUsed(result.llm_used)
    setNotes({
      truncated: result.truncated,
      tacticTags: result.tactic_tags,
      unknownTags: result.unknown_tags,
      language: result.language,
    })
  }

  return (
    <div className="app">
      <header>
        <h1>SOC TIP</h1>
        <p className="muted">
          Incidens-elemzés MITRE ATT&amp;CK alapon: mi történhetett még, mi jöhet ezután, és hol érdemes védekezni.
        </p>
      </header>
      {/* One column, in the order of the work: every input step comes before the
          results, so the analyst goes through all of them on the way down */}
      <main className="layout">
        {/* The environment is optional, so it is no step of its own: it sits in the input
            card just before the button, where the extraction can still use it */}
        <IncidentInput tactics={tactics} environment={environment} onExtracted={handleExtracted}>
          {(running) => (
            <EnvironmentPicker
              items={environmentItems}
              selected={environment}
              onChange={chooseEnvironment}
              disabled={running}
            />
          )}
        </IncidentInput>
        <ObservedList
          observed={observed}
          suggestions={suggestions}
          behaviors={behaviors}
          translation={translation}
          llmUsed={llmUsed}
          notes={notes}
          onChange={setObserved}
          updated={change !== null && !change.first && observed.length > 0}
        />
        {/* An emptied list shows no stale result from before */}
        <Results
          result={observed.length > 0 ? analysis : null}
          tactics={tactics}
          loading={analyzing}
          error={observed.length > 0 ? analysisError : null}
          change={change}
        />
      </main>
    </div>
  )
}
