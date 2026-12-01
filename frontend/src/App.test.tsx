// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from './App'
import type { ExtractResponse, ModelOption, Technique } from './types'

const MODELS: ModelOption[] = [
  { id: 'local', label: 'Local (qwen3:4b)', cloud: false, available: true, reason: '' },
  { id: 'openrouter:gemini', label: 'Gemini 3.8 Flash', cloud: true, available: true, reason: '' },
]
const CATALOG: Technique[] = [
  { id: 'T1059', name: 'Command and Scripting Interpreter', parent: null, tactic_orders: [3], platforms: [], description: '' },
]
const EXTRACTED: ExtractResponse = {
  techniques: [{
    technique_id: 'T1059', name: 'Command and Scripting Interpreter', confidence: 1, reason: '', source: 'tag',
    explanation: [],
  }],
  suggestions: [], llm_used: null, behaviors: [], translation: '', language: null, truncated: false,
  unknown_tags: [], indicators: [{ kind: 'ip', value: '10.0.0.5' }],
}

vi.mock('./api', async (importOriginal) => {
  const original = await importOriginal<typeof import('./api')>()
  return {
    ...original,
    api: {
      ...original.api,
      tactics: vi.fn(async () => []),
      models: vi.fn(async () => MODELS),
      techniqueCatalog: vi.fn(async () => CATALOG),
      extractWithProgress: vi.fn(async () => EXTRACTED),
      analyze: vi.fn(() => new Promise(() => {})), // the result is not needed here
      health: vi.fn(async () => ({ status: 'ok' })),
    },
  }
})

vi.mock('./components/GraphView', () => ({ GraphView: () => <div data-testid="graph" /> }))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  localStorage.clear() // the model choice is remembered
})

const description = () => screen.getByPlaceholderText(/non-admin account/) as HTMLTextAreaElement

async function addTagAndExtract() {
  render(<App />)
  const technique = await screen.findByRole('combobox', { name: 'Technique' })
  await waitFor(() => expect((technique as HTMLSelectElement).disabled).toBe(false))
  fireEvent.change(technique, { target: { value: 'T1059' } })
  fireEvent.click(screen.getByRole('button', { name: '+ Add' }))
  expect(screen.getByRole('list', { name: 'Selected tags' })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Add tags' }))
  // In the observed list now
  await waitFor(() => expect(screen.queryByText(/No techniques yet/)).toBeNull())
}

describe('App', () => {
  it('empties the tag picker once its tags are in the observed list', async () => {
    await addTagAndExtract()
    expect(screen.queryByRole('list', { name: 'Selected tags' })).toBeNull()
    // The values of the description are listed with the observed techniques
    expect(screen.getByText('Values in the description:').parentElement?.textContent).toContain('10.0.0.5')
  })

  it('starts a new incident after asking, and keeps everything if the analyst says no', async () => {
    await addTagAndExtract()
    fireEvent.change(description(), { target: { value: 'The attacker ran PowerShell.' } })

    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    fireEvent.click(screen.getByRole('button', { name: 'New incident' }))
    expect(confirm).toHaveBeenCalledOnce()
    expect(description().value).toBe('The attacker ran PowerShell.')
    expect(screen.queryByText(/No techniques yet/)).toBeNull()

    confirm.mockReturnValue(true)
    fireEvent.click(screen.getByRole('button', { name: 'New incident' }))
    expect(description().value).toBe('')
    expect(screen.getByText(/No techniques yet/)).toBeTruthy()
  })

  it('starts a new incident when the model is switched after an extraction', async () => {
    await addTagAndExtract()
    const cloud = () => screen.getByRole('radio', { name: 'Cloud' }) as HTMLInputElement

    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    fireEvent.click(cloud())
    expect(confirm).toHaveBeenCalledOnce()
    expect(cloud().checked).toBe(false) // declined: the model and the results stay
    expect(screen.queryByText(/No techniques yet/)).toBeNull()

    confirm.mockReturnValue(true)
    fireEvent.click(cloud())
    expect(screen.getByText(/No techniques yet/)).toBeTruthy()
    await waitFor(() => expect(cloud().checked).toBe(true)) // the new incident keeps the new model
  })

  it('switches the model without asking before any extraction, keeping the text', async () => {
    render(<App />)
    await waitFor(() => expect(screen.getByRole('radio', { name: 'Cloud' }).hasAttribute('disabled')).toBe(false))
    fireEvent.change(description(), { target: { value: 'The attacker ran PowerShell.' } })
    const confirm = vi.spyOn(window, 'confirm')
    fireEvent.click(screen.getByRole('radio', { name: 'Cloud' }))
    expect(confirm).not.toHaveBeenCalled()
    expect(description().value).toBe('The attacker ran PowerShell.')
  })

  it('does not ask when there is nothing to lose', async () => {
    render(<App />)
    const confirm = vi.spyOn(window, 'confirm')
    fireEvent.click(screen.getByRole('button', { name: 'New incident' }))
    expect(confirm).not.toHaveBeenCalled()
  })
})
