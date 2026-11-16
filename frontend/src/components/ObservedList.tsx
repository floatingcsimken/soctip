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
  /** The results below were recomputed after an edit of this list (or of the environment). */
  updated?: boolean
}

const SOURCE_LABELS: Record<Observed['source'], string> = {
  llm: 'modell',
  search: 'keresés',
  tag: 'tag',
  manual: 'kézi',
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
      <h2>2. Megfigyelt technikák</h2>
      {llmUsed === false && (
        <p className="warning small">
          A nyelvi modell nem volt elérhető, ezek csak a legközelebbi keresési találatok – ellenőrizd őket.
        </p>
      )}
      {notes.truncated && (
        <p className="warning small">A leírás hosszú volt: a modell csak az elejét olvasta el.</p>
      )}
      {notes.unknownTags.length > 0 && (
        <p className="warning small">
          Nem technika vagy taktika az ATT&amp;CK v20.0-ban: {notes.unknownTags.join(', ')} (lehet egy régebbi
          kiadás azonosítója, vagy csoport-, szoftvertag).
        </p>
      )}
      {notes.tacticTags.length > 0 && (
        <p className="muted small">Taktika-tagek (a felismerés ezt tippként kapta): {notes.tacticTags.join(', ')}</p>
      )}
      {(behaviors.length > 0 || translation) && (
        <details className="small">
          <summary>Hogyan értette a modell a leírást? ({behaviors.length} lépés)</summary>
          {notes.language && (
            <p className="muted">
              {notes.language === 'hu'
                ? 'Magyar szövegként kezelte: előbb angolra fordította.'
                : 'Angol szövegként kezelte: fordítás nélkül bontotta lépésekre.'}
            </p>
          )}
          {translation && (
            <p>
              <strong>Fordítás:</strong> {translation}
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
        <p className="muted">Még nincs technika. Indíts felismerést, vagy keress rá lent.</p>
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
                  aria-label={`${o.name} eltávolítása`}
                  onClick={() => onChange(removeObserved(observed, o.technique_id))}
                >
                  ✕
                </button>
              </div>
              <label className="confidence small">
                Megbízhatóság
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
                  <summary>Miért?</summary>
                  <Explanation lines={o.explanation} />
                </details>
              )}
            </li>
          ))}
        </ul>
      )}

      {open.length > 0 && (
        <div>
          <h3>Javaslatok</h3>
          <p className="muted small">Közeli technikák, amelyeket a modell nem választott ki.</p>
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
            <summary>Miért ezek?</summary>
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
          <a href="#results">Az eredmény frissült ↓</a>
        </p>
      )}
    </section>
  )
}
