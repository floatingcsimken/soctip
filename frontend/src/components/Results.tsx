import { Fragment, useState, type CSSProperties } from 'react'

import { describeChange, freshIds, type AnalysisChange } from '../changes'
import { formatCoverage, formatLift, formatProbability, formatSupport } from '../format'
import { DEFAULT_LIMITS } from '../graph'
import { summarize } from '../summary'
import type { AnalyzeResponse, Candidate, Tactic } from '../types'
import { AttackText, CandidateDetails, Explanation } from './AttackText'
import { GraphView } from './GraphView'

interface Props {
  result: AnalyzeResponse | null
  tactics: Tactic[]
  loading: boolean
  error: string | null
  /** What changed since the analysis shown before (null: nothing to report). */
  change?: AnalysisChange | null
}

export function Results({ result, tactics, loading, error, change = null }: Props) {
  if (error)
    return (
      <section className="card error" role="alert">
        {error}
      </section>
    )
  if (!result) {
    return (
      <section className="card muted">
        Adj meg legalább egy megfigyelt technikát, és itt megjelenik, mi következhet.
      </section>
    )
  }

  const fresh = freshIds(change)

  return (
    <div id="results" className={`results ${loading ? 'stale' : ''}`} aria-busy={loading}>
      {change && (
        <p role="status" className="update-note small">
          {describeChange(change, result.observed.length)}
        </p>
      )}
      <dl className="summary card">
        {summarize(result, tactics).map((item) => (
          <div key={item.label}>
            <dt className="muted small">{item.label}</dt>
            <dd>
              {item.id && <span className="tid">{item.id}</span>} {item.value}
            </dd>
          </div>
        ))}
      </dl>

      <GraphView analysis={result} tactics={tactics} fresh={fresh} />

      <CandidateTable
        title="Valószínű következő lépések"
        hint="A támadó jelenlegi fázisa utáni technikák, valószínűség szerint."
        candidates={result.next_steps}
        fresh={fresh}
      />

      <section className="card">
        <h2>Kritikus védekezési pontok</h2>
        <p className="muted small">
          Mitigációk aszerint, hogy a valószínű lépések közül (következők és nem látottak) várhatóan hányat
          blokkolnak. A lefedettség ez a várható lépésszám.
        </p>
        {result.mitigations.length === 0 ? (
          <p className="muted">Nincs a valószínű lépésekhez kapcsolódó mitigáció.</p>
        ) : (
          <ol className="mitigations">
            {result.mitigations.map((m, index) => (
              <li key={m.id} className={index < DEFAULT_LIMITS.critical ? 'critical' : ''}>
                <div>
                  <span className="tid">{m.id}</span> <strong>{m.name}</strong>
                  <span className="muted small"> – lefedettség {formatCoverage(m.coverage)}</span>
                </div>
                <div className="muted small">Blokkolja: {formatSupport(m.covered_techniques, 6)}</div>
                <details className="small">
                  <summary>ATT&amp;CK leírás</summary>
                  <AttackText text={m.description} />
                </details>
              </li>
            ))}
          </ol>
        )}
      </section>

      <CandidateTable
        title="Valószínűleg megtörtént, de nem látott"
        hint="Korábbi fázisok technikái, amelyek a hasonló támadásokban jellemzően előfordultak."
        candidates={result.missed_steps}
        fresh={fresh}
      />

      <section className="card">
        <h2>Hasonló ismert támadók</h2>
        <p className="muted small">
          A ritka közös technika többet számít, mint az, amelyet szinte minden támadó használ.
        </p>
        <ul className="patterns">
          {result.similar_patterns.map((p) => (
            <li key={p.id}>
              <strong>{p.name}</strong>{' '}
              <span className="muted small">
                ({p.kind === 'Group' ? 'csoport' : 'kampány'}, hasonlóság {formatProbability(p.similarity)},
                közös: {p.shared_techniques.join(', ')})
              </span>
              <details className="small">
                <summary>Miért hasonló?</summary>
                <Explanation lines={p.explanation} />
              </details>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}

function CandidateTable({
  title,
  hint,
  candidates,
  fresh,
}: {
  title: string
  hint: string
  candidates: Candidate[]
  /** Candidates new since the analysis shown before: highlighted and marked. */
  fresh: Set<string>
}) {
  const [open, setOpen] = useState<string | null>(null)

  return (
    <section className="card">
      <h2>{title}</h2>
      <p className="muted small">{hint} Kattints egy technikára az indoklásért és az ATT&amp;CK leírásért.</p>
      {candidates.length === 0 ? (
        <p className="muted">Nincs jelölt.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Technika</th>
                <th>Valószínűség</th>
                <th title="Hányszor valószínűbb ebben az esetben, mint átlagosan">Lift</th>
                <th>Alátámasztja</th>
              </tr>
            </thead>
            <tbody>
              {candidates.map((c) => (
                <Fragment key={c.technique_id}>
                <tr className={fresh.has(c.technique_id) ? 'fresh' : undefined}>
                  <td>
                    <button
                      type="button"
                      className="link"
                      aria-expanded={open === c.technique_id}
                      onClick={() => setOpen(open === c.technique_id ? null : c.technique_id)}
                    >
                      <span className="tid">{c.technique_id}</span> {c.name}
                    </button>
                    {fresh.has(c.technique_id) && <span className="badge badge-new">új</span>}
                  </td>
                  <td>
                    <div className="bar" style={{ '--value': c.probability } as CSSProperties}>
                      {formatProbability(c.probability)}
                    </div>
                  </td>
                  <td className={c.lift >= 1.5 ? 'distinctive' : ''}>{formatLift(c.lift)}</td>
                  <td className="small">{formatSupport(c.supporting_patterns.map((p) => p.name))}</td>
                </tr>
                {open === c.technique_id && (
                  <tr className="expanded">
                    <td colSpan={4}>
                      <CandidateDetails candidate={c} />
                    </td>
                  </tr>
                )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
