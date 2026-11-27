import { forStep } from '../indicators'
import type { Candidate } from '../types'
import { useIncidentValues } from '../incidentValues'
import { IndicatorList } from './Indicators'

/** The ATT&CK description of a technique or mitigation, paragraph by paragraph. */
export function AttackText({ text }: { text: string }) {
  if (!text) return <p className="muted small">No MITRE ATT&amp;CK description.</p>
  return (
    <div className="attack-text small" lang="en">
      {text.split('\n\n').map((paragraph, index) => (
        <p key={index}>{paragraph}</p>
      ))}
    </div>
  )
}

/** The ATT&CK description behind a disclosure, closed by default: the reasoning comes first. */
export function CollapsedAttackText({ text }: { text: string }) {
  return (
    <details className="small">
      <summary>MITRE ATT&amp;CK description</summary>
      <AttackText text={text} />
    </details>
  )
}

/** Why the system got to a result: English sentences filled from the computed evidence. */
export function Explanation({ lines }: { lines: string[] }) {
  if (lines.length === 0) return null
  return (
    <ul className="explanation small" lang="en">
      {lines.map((line, index) => (
        <li key={index}>{line}</li>
      ))}
    </ul>
  )
}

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
