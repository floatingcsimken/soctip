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
