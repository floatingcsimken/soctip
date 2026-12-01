/**
 * A small "?" next to a label: its explanation appears on hover, and on keyboard focus
 * (the "?" is focusable), instead of a title attribute that is easy to miss.
 */
export function Hint({ text, align = 'center' }: { text: string; align?: 'center' | 'end' }) {
  // "end": the explanation opens leftwards, for a "?" at the right edge of a card or table
  return (
    <span className={align === 'end' ? 'hint hint-end' : 'hint'} tabIndex={0} role="button" aria-label={`Help: ${text}`}>
      <span aria-hidden="true">?</span>
      <span className="hint-text" role="tooltip">
        {text}
      </span>
    </span>
  )
}
