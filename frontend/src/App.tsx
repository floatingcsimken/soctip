import { useEffect, useState } from 'react'

import { api } from './api'
import { IncidentInput } from './components/IncidentInput'
import { ObservedList } from './components/ObservedList'
import { PlatformFilter } from './components/PlatformFilter'
import { Results } from './components/Results'
import { addObserved, fromExtracted } from './observed'
import type { AnalyzeResponse, ExtractResponse, ExtractedTechnique, Observed, Tactic } from './types'
import type { ExtractionNotes } from './components/ObservedList'

const ANALYZE_DEBOUNCE_MS = 300

export default function App() {
  const [observed, setObserved] = useState<Observed[]>([])
  const [suggestions, setSuggestions] = useState<ExtractedTechnique[]>([])
  const [behaviors, setBehaviors] = useState<string[]>([])
  const [llmUsed, setLlmUsed] = useState<boolean | null>(null)
  const [translation, setTranslation] = useState('')
  const [notes, setNotes] = useState<ExtractionNotes>({ truncated: false, tacticTags: [], unknownTags: [] })
  const [platforms, setPlatforms] = useState<string[]>([])
  const [tactics, setTactics] = useState<Tactic[]>([])
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([])
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisError, setAnalysisError] = useState<string | null>(null)

  useEffect(() => {
    api.platforms().then(setPlatforms).catch(() => setPlatforms([]))
    api.tactics().then(setTactics).catch(() => setTactics([]))
  }, [])

  // The analysis takes milliseconds, so it reruns automatically on every edit
  useEffect(() => {
    if (observed.length === 0) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      setAnalyzing(true)
      api
        .analyze(
          observed.map((o) => ({ technique_id: o.technique_id, confidence: o.confidence })),
          selectedPlatforms,
          controller.signal,
        )
        .then((result) => {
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
  }, [observed, selectedPlatforms])

  function handleExtracted(result: ExtractResponse) {
    setObserved((current) => addObserved(current, result.techniques.map(fromExtracted)))
    setSuggestions(result.suggestions)
    setBehaviors(result.behaviors)
    setTranslation(result.translation)
    setLlmUsed(result.llm_used)
    setNotes({ truncated: result.truncated, tacticTags: result.tactic_tags, unknownTags: result.unknown_tags })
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
        <IncidentInput tactics={tactics} onExtracted={handleExtracted} />
        <ObservedList
          observed={observed}
          suggestions={suggestions}
          behaviors={behaviors}
          translation={translation}
          llmUsed={llmUsed}
          notes={notes}
          onChange={setObserved}
        />
        <PlatformFilter platforms={platforms} selected={selectedPlatforms} onChange={setSelectedPlatforms} />
        {/* An emptied list shows no stale result from before */}
        <Results
          result={observed.length > 0 ? analysis : null}
          tactics={tactics}
          loading={analyzing}
          error={observed.length > 0 ? analysisError : null}
        />
      </main>
    </div>
  )
}
