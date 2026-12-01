import { formatCoverage } from '../format'
import { useIncidentValues } from '../incidentValues'
import { forMitigation } from '../indicators'
import type { MitigationScore } from '../types'
import { ApplyCard } from './ApplyCard'
import { CollapsedAttackText } from './AttackText'
import { Explanation } from './Explanation'
import { Hint } from './Hint'
import { IndicatorList } from './Indicators'

/** The top mitigations, highlighted as the critical defence points. */
const CRITICAL_POINTS = 3

/** The mitigations, most effective first: why each, what it applies to, how to apply it. */
export function DefencePoints({ mitigations }: { mitigations: MitigationScore[] }) {
  const { indicators } = useIncidentValues()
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
              <div className="mitigation-head">
                <span className="rank" aria-hidden="true">
                  {index + 1}
                </span>
                <span className="tid">{m.id}</span> <strong>{m.name}</strong>
                {index < CRITICAL_POINTS && <span className="badge badge-critical">critical</span>}
                <span className="coverage small">
                  expected to stop {formatCoverage(m.coverage)} likely steps{' '}
                  <Hint text="How many of the likely steps (next and probably missed) it is expected to stop: the sum of their probabilities. A score for comparing mitigations, not a calibrated count." align="end" />
                </span>
              </div>
              <Explanation lines={m.explanation} />
              <IndicatorList label="Apply to:" indicators={forMitigation(indicators, m.id)} />
              <ApplyCard mitigation={m} />
              <CollapsedAttackText text={m.description} />
            </li>
          ))}
        </ol>
      )}
    </>
  )
}
