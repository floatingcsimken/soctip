import { formatProbability } from '../format'
import { addObserved, fromExtracted, removeObserved, setConfidence } from '../observed'
import type { ExtractedTechnique, Observed } from '../types'
import { TechniqueSearch } from './TechniqueSearch'

interface Props {
  observed: Observed[]
  suggestions: ExtractedTechnique[]
  behaviors: string[]
  translation: string
  llmUsed: boolean | null // null: no extraction yet
  onChange: (observed: Observed[]) => void
}

const SOURCE_LABELS: Record<Observed['source'], string> = {
  llm: 'modell',
  search: 'keresés',
  manual: 'kézi',
}

export function ObservedList({ observed, suggestions, behaviors, translation, llmUsed, onChange }: Props) {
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
      {(behaviors.length > 0 || translation) && (
        <details className="small">
          <summary>Hogyan értette a modell a leírást? ({behaviors.length} lépés)</summary>
          {translation && (
            <p>
              <strong>Fordítás:</strong> {translation}
            </p>
          )}
          <ul>
            {behaviors.map((b) => (
              <li key={b}>{b}</li>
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
              {o.reason && o.source === 'llm' && <div className="muted small">{o.reason}</div>}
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
                onClick={() => onChange(addObserved(observed, [fromExtracted(s)]))}
              >
                + <span className="tid">{s.technique_id}</span> {s.name}
              </button>
            ))}
          </div>
        </div>
      )}

      <TechniqueSearch
        onSelect={(t) =>
          onChange(
            addObserved(observed, [{ technique_id: t.id, name: t.name, confidence: 1, source: 'manual' }]),
          )
        }
      />
    </section>
  )
}
