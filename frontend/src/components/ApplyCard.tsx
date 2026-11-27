import type { MitigationScore } from '../types'

/** "How to apply" behind a disclosure: ATT&CK's guidance for the mitigation, step by step. */
export function ApplyCard({ mitigation }: { mitigation: MitigationScore }) {
  if (mitigation.apply.length === 0) return null

  return (
    <details className="small apply">
      <summary>How to apply</summary>
      <div className="apply-card" lang="en">
        <div className="apply-head">
          <span className="apply-key">Mitigation</span>
          <span>
            <span className="tid">{mitigation.id}</span> {mitigation.name}
          </span>
        </div>
        {mitigation.apply.map((step) => (
          <div key={step.technique_id} className="apply-step">
            <span className="apply-key">Technique</span>
            <span>
              <span className="tid">{step.technique_id}</span> {step.name}
            </span>
            {step.guidance.trim() && (
              <>
                <span className="apply-key">How to</span>
                <div className="apply-guidance">
                  {step.guidance.split('\n\n').map((paragraph, index) => (
                    <p key={index}>{paragraph}</p>
                  ))}
                </div>
              </>
            )}
          </div>
        ))}
        <p className="muted apply-source">Source: MITRE ATT&amp;CK guidance for this mitigation.</p>
      </div>
    </details>
  )
}
