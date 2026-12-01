import type { PatternRef } from '../types'

/**
 * Known attackers that used a technique. Collapsed it shows the first few names and how
 * many more; on hover (or keyboard focus) the whole list opens, each name a link to the
 * report ATT&CK cites for that use (or, without one, to its ATT&CK page), with the source.
 */
export function KnownUsers({ patterns, shown = 3 }: { patterns: PatternRef[]; shown?: number }) {
  if (patterns.length === 0) return null
  const rest = patterns.length - shown
  return (
    <span className="known-users" tabIndex={0} aria-label={`${patterns.length} known attackers, open the list`}>
      <span className="known-users-summary">
        {patterns
          .slice(0, shown)
          .map((p) => p.name)
          .join(', ')}
        {rest > 0 && <span className="muted"> +{rest} more</span>}
        <span className="known-users-caret" aria-hidden="true">
          {' '}
          ▾
        </span>
      </span>
      <ul className="known-users-list" aria-label="Known attackers">
        {patterns.map((p) => (
          <li key={p.id}>
            {p.url ? (
              <a href={p.url} target="_blank" rel="noopener noreferrer">
                {p.name}
              </a>
            ) : (
              p.name
            )}
            <span className="muted"> · {p.source || (p.url ? 'MITRE ATT&CK' : 'no source')}</span>
          </li>
        ))}
      </ul>
    </span>
  )
}
