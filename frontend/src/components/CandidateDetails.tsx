import { useIncidentValues } from '../incidentValues'
import { forStep } from '../indicators'
import type { Candidate } from '../types'
import { CollapsedAttackText } from './AttackText'
import { Explanation } from './Explanation'
import { IndicatorList } from './Indicators'

/** Why a candidate got its place, and what the technique is (table row and graph panel). */
export function CandidateDetails({ candidate }: { candidate: Candidate }) {
  const { indicators, tactics } = useIncidentValues()
  return (
    <div className="candidate-details">
      <h4>Why here?</h4>
      <Explanation lines={candidate.explanation} />
      <IndicatorList label="Check in your data:" indicators={forStep(indicators, candidate.tactic_orders, tactics)} />
      <CollapsedAttackText text={candidate.description} />
    </div>
  )
}
