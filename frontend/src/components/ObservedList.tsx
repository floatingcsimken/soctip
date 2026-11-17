import { formatProbability } from '../format'
import { addObserved, fromExtracted, removeObserved, setConfidence } from '../observed'
import type { ExtractedTechnique, Observed } from '../types'
import { Explanation } from './AttackText'
import { TechniqueSearch } from './TechniqueSearch'

/** What the last extraction says about its own input. */
export interface ExtractionNotes {
  truncated: boolean
  tacticTags: string[]
  unknownTags: string[]
  /** The backend's decision (not the UI's guess while typing): did the model translate? */
  language: 'hu' | 'en' | null
}

interface Props {
  observed: Observed[]
  suggestions: ExtractedTechnique[]
  behaviors: string[]
  translation: string
  llmUsed: boolean | null // null: no extraction yet, or tags only
  notes: ExtractionNotes
  onChange: (observed: Observed[]) => void
  /** The results below were recomputed after an edit of this list. */
  updated?: boolean
}

const SOURCE_LABELS: Record<Observed['source'], string> = {
  llm: 'model',
  search: 'search',
  tag: 'tag',
  manual: 'manual',
}

export function ObservedList({
  observed,
  suggestions,
  behaviors,
  translation,
  llmUsed,
  notes,
  onChange,
  updated = false,
}: Props) {
  const present = new Set(observed.map((o) => o.technique_id))
  const open = suggestions.filter((s) => !present.has(s.technique_id))

  return (
    <section className="card">
      <h2>2. Observed techniques</h2>
      {llmUsed === false && (
        <p className="warning small">
          The language model was not available: these are only the closest search hits – check them.
        </p>
      )}
      {notes.truncated && (
        <p className="warning small">The description was long: the model read only its beginning.</p>
      )}
      {notes.unknownTags.length > 0 && (
        <p className="warning small">
          Not a technique or tactic in ATT&amp;CK v20.0: {notes.unknownTags.join(', ')} (perhaps an ID from an
          older release, or a group or software tag).
        </p>
      )}
      {notes.tacticTags.length > 0 && (
        <p className="muted small">Tactic tags (passed to the extraction as hints): {notes.tacticTags.join(', ')}</p>
      )}
      {(behaviors.length > 0 || translation) && (
        <details className="small">
          <summary>How did the model read the description? ({behaviors.length} {behaviors.length === 1 ? 'step' : 'steps'})</summary>
          {notes.language && (
            <p className="muted">
              {notes.language === 'hu'
                ? 'Treated as Hungarian text: translated to English first.'
                : 'Treated as English text: split into steps without translation.'}
            </p>
          )}
          {translation && (
            <p>
              <strong>Translation:</strong> {translation}
            </p>
          )}
          <ul>
            {behaviors.map((b, index) => (
              <li key={index}>{b}</li>
            ))}
          </ul>
        </details>
      )}

      {observed.length === 0 ? (
        <p className="muted">No techniques yet. Run the extraction, or search below.</p>
      ) : (
        <ul className="observed">
          {observed.map((o) => (
            <li key={o.technique_id}>
              <div className="observed-main">
                <span className="tid">{o.technique_id}</span>
                <span>{o.name}</span>
                <span className={`badge badge-${o.source}`}>{SOURCE_LABELS[o.source]}</span>
                <button
                  type="button"
                  className="icon"
                  aria-label={`Remove ${o.name}`}
                  onClick={() => onChange(removeObserved(observed, o.technique_id))}
                >
                  ✕
                </button>
              </div>
              <label className="confidence small">
                Confidence
                <input
                  type="range"
                  min={0.05}
                  max={1}
                  step={0.05}
                  value={o.confidence}
                  onChange={(e) => onChange(setConfidence(observed, o.technique_id, Number(e.target.value)))}
                />
                <span>{formatProbability(o.confidence)}</span>
              </label>
              {o.explanation && o.explanation.length > 0 && (
                <details className="small">
                  <summary>Why?</summary>
                  <Explanation lines={o.explanation} />
                </details>
              )}
            </li>
          ))}
        </ul>
      )}

      {open.length > 0 && (
        <div>
          <h3>Suggestions</h3>
          <p className="muted small">Close techniques the model did not choose.</p>
          <div className="chips">
            {open.map((s) => (
              <button
                type="button"
                key={s.technique_id}
                className="chip"
                title={s.explanation.join('\n')}
                onClick={() => onChange(addObserved(observed, [fromExtracted(s)]))}
              >
                + <span className="tid">{s.technique_id}</span> {s.name}
              </button>
            ))}
          </div>
          {/* The tooltip is for the mouse; this list reaches keyboard and touch users too */}
          <details className="small">
            <summary>Why these?</summary>
            <ul className="suggestion-reasons">
              {open.map((s) => (
                <li key={s.technique_id}>
                  <span className="tid">{s.technique_id}</span> {s.name}
                  <Explanation lines={s.explanation} />
                </li>
              ))}
            </ul>
          </details>
        </div>
      )}

      <TechniqueSearch
        onSelect={(t) =>
          onChange(
            addObserved(observed, [{ technique_id: t.id, name: t.name, confidence: 1, source: 'manual' }]),
          )
        }
      />
      {/* The results may be out of sight below; the status bar there tells what changed */}
      {updated && (
        <p className="small">
          <a href="#results">The results were updated ↓</a>
        </p>
      )}
    </section>
  )
}
