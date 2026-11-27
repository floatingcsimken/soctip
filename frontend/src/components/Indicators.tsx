import { KIND_LABELS } from '../indicators'
import type { Indicator } from '../types'

/** A labelled line of values, as written in the incident; nothing without values. */
export function IndicatorList({ label, indicators }: { label: string; indicators: Indicator[] }) {
  if (indicators.length === 0) return null
  return (
    <p className="indicators small">
      <strong>{label}</strong>{' '}
      {indicators.map((i) => (
        <span key={`${i.kind} ${i.value}`} className="indicator" title={KIND_LABELS[i.kind]}>
          <span className="indicator-kind">{KIND_LABELS[i.kind]}</span> {i.value}
        </span>
      ))}
    </p>
  )
}
