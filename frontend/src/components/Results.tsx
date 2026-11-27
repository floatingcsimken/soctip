import { describeChange, freshIds, type AnalysisChange } from '../changes'
import { summarize } from '../summary'
import type { AnalyzeResponse, Tactic } from '../types'
import { CandidateTable } from './CandidateTable'
import { DefencePoints } from './DefencePoints'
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
      <dl className="summary">
        {summarize(result).map((item) => (
          <div key={item.label} className={`summary-tile summary-${item.kind}`}>
            <dt>{item.label}</dt>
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
