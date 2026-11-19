import { useState } from 'react'

import { applyCard } from '../applyCard'
import type { MitigationScore } from '../types'

/** "How to apply" behind a disclosure: the YAML card and a button to copy it. */
export function ApplyCard({ mitigation }: { mitigation: MitigationScore }) {
  const [copied, setCopied] = useState<'yes' | 'failed' | null>(null)
  if (mitigation.apply.length === 0) return null
  const card = applyCard(mitigation)

  async function copy() {
    try {
      await navigator.clipboard.writeText(card)
      setCopied('yes')
    } catch {
      setCopied('failed') // e.g. no clipboard permission: the text can still be selected
    }
  }

  return (
    <details className="small apply">
      <summary>How to apply</summary>
      <p className="muted">
        ATT&amp;CK's guidance for this mitigation against its most probable steps. Sigma-like layout, but not a
        detection rule.
      </p>
      <pre className="apply-card" lang="en">
        {card}
      </pre>
      <button type="button" className="secondary" onClick={copy}>
        Copy as YAML
      </button>
      <span className="muted" role="status">
        {copied === 'yes' ? ' Copied.' : copied === 'failed' ? ' Could not copy; select the text instead.' : ''}
      </span>
    </details>
  )
}
