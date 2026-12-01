import { describe, expect, it } from 'vitest'

import { formatEta, startupView } from './startup'

describe('formatEta', () => {
  it('rounds to minutes, and to hours and minutes above 90 minutes', () => {
    expect(formatEta(20)).toBe('less than a minute')
    expect(formatEta(3300)).toBe('about 55 min')
    expect(formatEta(5700)).toBe('about 1 h 35 min')
  })
})

describe('startupView', () => {
  it('asks to wait or start the backend when it does not answer', () => {
    const view = startupView(null)
    expect(view.title).toMatch(/Waiting/)
    expect(view.detail).toMatch(/npm run start/)
    expect(view.fraction).toBeNull()
  })

  it('shows the index build with its progress and the time left', () => {
    const view = startupView({ status: 'loading', stage: 'index', done: 512, total: 3171, eta_seconds: 3300 })
    expect(view.title).toBe('Building the search index')
    expect(view.detail).toMatch(/^512 \/ 3171 documents embedded, about 55 min left/)
    expect(view.fraction).toBeCloseTo(512 / 3171)
  })

  it('leaves out the time when the backend has no estimate yet', () => {
    expect(startupView({ status: 'loading', stage: 'index', done: 0, total: 10, eta_seconds: null }).detail).toMatch(
      /^0 \/ 10 documents embedded\. /,
    )
  })

  it('shows the data loading stage and an error', () => {
    expect(startupView({ status: 'loading', stage: 'data' }).title).toBe('Starting the backend')
    const error = startupView({ status: 'error', error: 'Neo4j is not reachable' })
    expect(error.title).toMatch(/could not start/)
    expect(error.detail).toMatch(/^Neo4j is not reachable\. See backend\/logs/)
  })
})
