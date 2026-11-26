import { Fragment, useState, type CSSProperties } from 'react'

import { describeChange, freshIds, type AnalysisChange } from '../changes'
import { formatCoverage, formatProbability, formatSupport, specificity, specificityTitle } from '../format'
import { summarize } from '../summary'
import type { AnalyzeResponse, Candidate, MitigationScore, Tactic } from '../types'
import { ApplyCard } from './ApplyCard'
import { AttackText, CandidateDetails } from './AttackText'
import { GraphView } from './GraphView'
import { Pager } from './Pager'

interface Props {
  result: AnalyzeResponse | null
  tactics: Tactic[]
  loading: boolean
  error: string | null
  /** What changed since the analysis shown before (null: nothing to report). */
  change?: AnalysisChange | null
}

/** The top mitigations, highlighted as the critical defence points. */
const CRITICAL_POINTS = 3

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
        Add at least one observed technique to see what may come next.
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

      <Pager
        label="Results"
        pages={[
          {
            id: 'next',
            title: 'Likely next steps',
            label: 'Next steps',
            fresh: result.next_steps.some((c) => fresh.has(c.technique_id)),
            content: (
              <CandidateTable
                hint="Techniques after the attacker's current phase, by probability."
                candidates={result.next_steps}
                fresh={fresh}
              />
            ),
          },
          {
            id: 'defence',
            title: 'Critical defence points',
            label: 'Defence points',
            content: <DefencePoints mitigations={result.mitigations} />,
          },
        ]}
      />
    </div>
  )
}

function DefencePoints({ mitigations }: { mitigations: MitigationScore[] }) {
  return (
    <>
      <p className="muted small">
        Mitigations ranked by how many of the likely steps (including the unobserved ones marked in the graph)
        they are expected to block. Coverage is this expected number of steps.
      </p>
      {mitigations.length === 0 ? (
        <p className="muted">No mitigation applies to the likely steps.</p>
      ) : (
        <ol className="mitigations">
          {mitigations.map((m, index) => (
            <li key={m.id} className={index < CRITICAL_POINTS ? 'critical' : ''}>
              <div>
                <span className="tid">{m.id}</span> <strong>{m.name}</strong>
                <span
                  className="muted small"
                  title="How many of the likely steps (next and probably missed) it is expected to stop: the sum of their probabilities"
                >
                  {' '}– expected to stop {formatCoverage(m.coverage)} likely steps
                </span>
              </div>
              {m.explanation ? (
                <p className="explanation-text small" lang="en">
                  {m.explanation}
                </p>
              ) : (
                <div className="muted small">Blocks: {formatSupport(m.covered_techniques, 6)}</div>
              )}
              <ApplyCard mitigation={m} />
              <details className="small">
                <summary>ATT&amp;CK description</summary>
                <AttackText text={m.description} />
              </details>
            </li>
          ))}
        </ol>
      )}
    </>
  )
}

function CandidateTable({
  hint,
  candidates,
  fresh,
}: {
  hint: string
  candidates: Candidate[]
  /** Candidates new since the analysis shown before: highlighted and marked. */
  fresh: Set<string>
}) {
  const [open, setOpen] = useState<string | null>(null)

  return (
    <>
      <p className="muted small">{hint} Click a technique for the reasoning and the ATT&amp;CK description.</p>
      {candidates.length === 0 ? (
        <p className="muted">No candidates.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Technique</th>
                <th>Probability</th>
                <th title="Probability says how likely a step is; this says how typical it is of this incident compared with known attackers in general. A generic step (e.g. PowerShell) can be likely yet tell little about this attacker.">
                  Specific to this case
                </th>
                <th>Supported by</th>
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
                    {fresh.has(c.technique_id) && <span className="badge badge-new">new</span>}
                  </td>
                  <td>
                    <div className="bar" style={{ '--value': c.probability } as CSSProperties}>
                      {formatProbability(c.probability)}
                    </div>
                  </td>
                  <td className={specificity(c.lift).distinctive ? 'distinctive' : ''} title={specificityTitle(c.lift)}>
                    {specificity(c.lift).label}
                  </td>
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
    </>
  )
}
