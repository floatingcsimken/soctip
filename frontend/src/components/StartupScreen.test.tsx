// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '../App'
import { api } from '../api'

vi.mock('../api', async (importOriginal) => {
  const original = await importOriginal<typeof import('../api')>()
  return { ...original, api: { ...original.api, health: vi.fn(), tactics: vi.fn(async () => []) } }
})

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('StartupScreen', () => {
  it('shows the index build instead of the incident while the backend loads', async () => {
    vi.mocked(api.health).mockResolvedValue({ status: 'loading', stage: 'index', done: 64, total: 3171, eta_seconds: 3900 })
    render(<App />)
    expect(await screen.findByText('Building the search index')).toBeTruthy()
    expect(screen.getByText(/64 \/ 3171 documents embedded, about 65 min left/)).toBeTruthy()
    expect(screen.getByRole('progressbar', { name: 'Search index progress' })).toBeTruthy()
    expect(screen.queryByText('Incident description')).toBeNull()
    expect(api.tactics).not.toHaveBeenCalled() // would get 503 while loading
  })

  it('says when the backend does not answer', async () => {
    vi.mocked(api.health).mockRejectedValue(new TypeError('Failed to fetch'))
    render(<App />)
    expect(await screen.findByText('Waiting for the backend')).toBeTruthy()
  })
})
