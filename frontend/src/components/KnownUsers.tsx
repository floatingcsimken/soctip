import type { PatternRef } from '../types'

/**
 * Known attackers that used a technique, each linked to the report ATT&CK cites for that
 * use (or, without one, to its ATT&CK page); the first few, then how many more.
 */
export function KnownUsers({ patterns, shown = 3 }: { patterns: PatternRef[]; shown?: number }) {
  const rest = patterns.length - shown
  return (
    <span className="known-users">
      {patterns.slice(0, shown).map((p, index) => (
        <span key={p.id}>
          {index > 0 && ', '}
          {p.url ? (
            <a
              href={p.url}
              target="_blank"
              rel="noopener noreferrer"
              title={p.source ? `Source: ${p.source}` : `${p.name} on MITRE ATT&CK`}
            >
              {p.name}
            </a>
          ) : (
            p.name
          )}
        </span>
      ))}
      {rest > 0 && <span className="muted"> +{rest} more</span>}
    </span>
  )
}
