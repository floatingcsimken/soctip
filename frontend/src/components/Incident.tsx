import { useEffect, useState } from 'react'

import { IncidentValues } from '../incidentValues'
import { mergeIndicators } from '../indicators'
import { addObserved, fromExtracted } from '../observed'
import type { ExtractResponse, ExtractedTechnique, Indicator, Observed, Tactic } from '../types'
import { useAnalysis } from '../useAnalysis'
import { IncidentInput } from './IncidentInput'
import { ObservedList, type ExtractionNotes } from './ObservedList'
import { Results } from './Results'

/** What the extractions of this incident found besides the techniques. */
interface Extraction {
  suggestions: ExtractedTechnique[]
  behaviors: string[]
  translation: string
  llmUsed: boolean | null // null: no extraction yet, or tags only
  notes: ExtractionNotes
  /** Concrete values of every extraction of this incident (IP, domain, hash, ...). */
  indicators: Indicator[]
}

const NO_EXTRACTION: Extraction = {
  suggestions: [],
  behaviors: [],
  translation: '',
  llmUsed: null,
  notes: { truncated: false, unknownTags: [], language: null },
  indicators: [],
}

interface Props {
  tactics: Tactic[]
  /** Whether there is anything to lose: input, or observed techniques. */
  onWorkChange: (work: boolean) => void
  /** Starts a new incident (the parent remounts this one with a new key). */
  onRestart: () => void
}

/**
 * One incident, from its description to the results. All of its state lives here, so a
 * new incident is a new mount: nothing has to be cleared by hand, and the inputs' own
 * state (text, tags, a running extraction, pages, open rows) starts over with it.
 */
export function Incident({ tactics, onWorkChange, onRestart }: Props) {
  const [observed, setObserved] = useState<Observed[]>([])
  const [extraction, setExtraction] = useState<Extraction>(NO_EXTRACTION)
  const [hasInput, setHasInput] = useState(false)
  const analysis = useAnalysis(observed)

  useEffect(() => {
    onWorkChange(hasInput || observed.length > 0)
  }, [hasInput, observed, onWorkChange])

  function handleExtracted(result: ExtractResponse) {
    setObserved((current) => addObserved(current, result.techniques.map(fromExtracted)))
    setExtraction((current) => ({
      suggestions: result.suggestions,
      behaviors: result.behaviors,
      translation: result.translation,
      llmUsed: result.llm_used,
      notes: { truncated: result.truncated, unknownTags: result.unknown_tags, language: result.language },
      indicators: mergeIndicators(current.indicators, result.indicators),
    }))
  }

  // Once a model has extracted from this incident, another model may not add to its
  // results: the switch starts a new incident. Before that, the typed text simply stays.
  function changeModel(): boolean {
    const extracted = observed.length > 0 || extraction.suggestions.length > 0 || extraction.behaviors.length > 0
    if (!extracted) return true
    if (!window.confirm('Switching the model starts a new incident: the current input and results will be cleared.'))
      return false
    onRestart()
    return true
  }

  return (
    // One column, in the order of the work: every input step comes before the results,
    // so the analyst goes through all of them on the way down
    <main className="layout">
      <IncidentInput
        tactics={tactics}
        onExtracted={handleExtracted}
        onModelChange={changeModel}
        onInputChange={setHasInput}
      />
      <ObservedList
        observed={observed}
        suggestions={extraction.suggestions}
        behaviors={extraction.behaviors}
        translation={extraction.translation}
        indicators={extraction.indicators}
        llmUsed={extraction.llmUsed}
        notes={extraction.notes}
        onChange={setObserved}
      />
      <IncidentValues.Provider value={{ indicators: extraction.indicators, tactics }}>
        <Results
          result={analysis.result}
          tactics={tactics}
          loading={analysis.loading}
          error={analysis.error}
          change={analysis.change}
        />
      </IncidentValues.Provider>
    </main>
  )
}
