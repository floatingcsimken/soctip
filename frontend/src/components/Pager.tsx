import { useState, type KeyboardEvent, type ReactNode } from 'react'

import { wrap } from '../pager'

export interface Page {
  id: string
  title: string
  /** Shorter label for the page buttons. */
  label: string
  /** Something on this page is new since the analysis shown before. */
  fresh?: boolean
  content: ReactNode
}

/**
 * Pages one after the other, wrapping around (‹ on the first page goes to the last).
 * Hidden pages stay mounted, so what was opened on them (a candidate's reasoning, a
 * "How to apply" card) is still open on return. No automatic paging.
 */
export function Pager({ pages, label }: { pages: Page[]; label: string }) {
  const [index, setIndex] = useState(0)
  const [direction, setDirection] = useState<'next' | 'previous' | null>(null)
  const current = Math.min(index, pages.length - 1)
  if (pages.length === 0) return null

  function go(target: number, towards: 'next' | 'previous') {
    setDirection(towards)
    setIndex(target)
  }
  const step = (delta: 1 | -1) => go(wrap(current, delta, pages.length), delta === 1 ? 'next' : 'previous')
  const previous = pages[wrap(current, -1, pages.length)]
  const next = pages[wrap(current, 1, pages.length)]

  function onKeyDown(event: KeyboardEvent<HTMLElement>) {
    // Arrow keys page, except where they already mean something (text fields)
    if ((event.target as HTMLElement).closest('input, textarea, select')) return
    if (event.key === 'ArrowRight') step(1)
    else if (event.key === 'ArrowLeft') step(-1)
    else return
    event.preventDefault()
  }

  return (
    <section className="card pager" aria-roledescription="carousel" aria-label={label} onKeyDown={onKeyDown}>
      <div className="pager-head">
        <button type="button" className="pager-arrow" aria-label={`Previous: ${previous.title}`} onClick={() => step(-1)}>
          ‹
        </button>
        <h2>
          {pages[current].title} <span className="muted small">{current + 1} / {pages.length}</span>
        </h2>
        <button type="button" className="pager-arrow" aria-label={`Next: ${next.title}`} onClick={() => step(1)}>
          ›
        </button>
      </div>
      <div className="pager-dots">
        {pages.map((page, i) => (
          <button
            key={page.id}
            type="button"
            className={`pager-dot ${i === current ? 'current' : ''}`}
            aria-current={i === current ? 'true' : undefined}
            onClick={() => i !== current && go(i, i > current ? 'next' : 'previous')}
          >
            {page.label}
            {page.fresh && i !== current && <span className="badge badge-new">new</span>}
          </button>
        ))}
      </div>
      {/* aria-live, not role="status": the update note of the results is the page's status */}
      <p className="sr-only" aria-live="polite">
        {direction ? `${pages[current].title}, page ${current + 1} of ${pages.length}` : ''}
      </p>
      {pages.map((page, i) => (
        <div
          key={page.id}
          className="pager-page"
          role="group"
          aria-roledescription="slide"
          aria-label={`${i + 1} of ${pages.length}: ${page.title}`}
          data-direction={i === current ? (direction ?? undefined) : undefined}
          hidden={i !== current}
        >
          {page.content}
        </div>
      ))}
    </section>
  )
}
