// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { diffAnalysis, type Shown } from '../changes'
import type { AnalyzeResponse, Candidate, EnvironmentItem, ModelOption } from '../types'
import { EnvironmentPicker } from './EnvironmentPicker'
import { IncidentInput } from './IncidentInput'
import { ModelPicker } from './ModelPicker'
import { Results } from './Results'

vi.mock('../api', async (importOriginal) => {
  const original = await importOriginal<typeof import('../api')>()
  return {
    ...original,
    api: {
      ...original.api,
      models: vi.fn(async () => MODELS),
      techniqueCatalog: vi.fn(async () => []),
      extractWithProgress: vi.fn(),
    },
  }
})

// Cytoscape needs a real canvas; the graph only receives the highlighted IDs here
vi.mock('./GraphView', () => ({
  GraphView: ({ fresh }: { fresh?: Set<string> }) => <div data-testid="graph">{[...(fresh ?? [])].join(',')}</div>,
}))

const MODELS: ModelOption[] = [
  { id: 'local', label: 'Lokális (qwen3:4b)', cloud: false, available: true, reason: '' },
  { id: 'openrouter:gemini', label: 'Gemini 3.8 Flash', cloud: true, available: true, reason: '' },
  { id: 'openrouter:opus', label: 'Claude Opus 5.5', cloud: true, available: false, reason: 'nincs API-kulcs' },
]

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('ModelPicker', () => {
  it('warns that the text leaves the machine only for a cloud model', () => {
    const { rerender } = render(<ModelPicker options={MODELS} value="local" onChange={() => {}} />)
    expect(screen.queryByText(/felhős szolgáltatóhoz kerül/)).toBeNull()
    rerender(<ModelPicker options={MODELS} value="openrouter:gemini" onChange={() => {}} />)
    expect(screen.getByText(/felhős szolgáltatóhoz kerül/)).toBeTruthy()
    // A model without its key cannot be chosen, and says why
    const opus = screen.getByRole('option', { name: /Claude Opus 5\.5 – nincs API-kulcs/ }) as HTMLOptionElement
    expect(opus.disabled).toBe(true)
  })

  it('cannot switch to cloud when no cloud model has a key', () => {
    const noKeys = MODELS.map((m) => (m.cloud ? { ...m, available: false, reason: 'nincs API-kulcs' } : m))
    render(<ModelPicker options={noKeys} value="local" onChange={() => {}} />)
    expect((screen.getByRole('radio', { name: 'Felhős' }) as HTMLInputElement).disabled).toBe(true)
    expect(screen.getByText(/most nem választható/)).toBeTruthy()
  })
})

describe('EnvironmentPicker', () => {
  const ITEMS: EnvironmentItem[] = [
    { id: 'linux', label: 'Linux-szerverek', group: 'Végpontok', platforms: ['Linux'] },
    { id: 'entra', label: 'Microsoft Entra ID', group: 'Identitás', platforms: ['Identity Provider'] },
  ]

  it('toggles items, shows their platforms and clears the filter', () => {
    const onChange = vi.fn()
    const { rerender } = render(<EnvironmentPicker items={ITEMS} selected={[]} onChange={onChange} />)
    fireEvent.click(screen.getByLabelText('Linux-szerverek'))
    expect(onChange).toHaveBeenLastCalledWith(['linux'])
    rerender(<EnvironmentPicker items={ITEMS} selected={['linux', 'entra']} onChange={onChange} />)
    expect(screen.getByText(/ATT&CK-platformok: Identity Provider, Linux/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Nincs szűrés' }))
    expect(onChange).toHaveBeenLastCalledWith([])
  })

  it('is locked while an extraction runs', () => {
    render(<EnvironmentPicker items={ITEMS} selected={[]} onChange={() => {}} disabled />)
    // Disabled through its fieldset: the input's own property stays false, its state does not
    expect(screen.getByLabelText('Linux-szerverek').matches(':disabled')).toBe(true)
  })
})

describe('IncidentInput', () => {
  async function renderInput() {
    const { api } = await import('../api')
    render(<IncidentInput tactics={[]} environment={['linux']} onExtracted={() => {}} />)
    await waitFor(() => expect(api.models).toHaveBeenCalled())
    return api
  }

  it('warns about Hungarian text with the local model, but lets it be sent', async () => {
    await renderInput()
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'A támadó letöltött egy fájlt.' } })
    expect(screen.getByText(/Magyar szövegnek tűnik/)).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Technikák felismerése' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('the Stop button aborts the request and says the model stopped too', async () => {
    const api = await renderInput()
    let signal: AbortSignal | undefined
    vi.mocked(api.extractWithProgress).mockImplementation(
      (_input, _onStage, s) =>
        new Promise((_resolve, reject) => {
          signal = s
          s?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
        }),
    )
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'The attacker ran PowerShell.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Technikák felismerése' }))
    // The request carries the model and the environment
    expect(vi.mocked(api.extractWithProgress).mock.calls[0][0]).toMatchObject({ model: 'local', environment: ['linux'] })

    fireEvent.click(await screen.findByRole('button', { name: /Leállítás/ }))
    expect(signal?.aborted).toBe(true)
    expect(await screen.findByText(/A modell is leállt/)).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull() // a stop is no error
  })
})

describe('Results', () => {
  it('shows an error as an alert, and a hint without a result', () => {
    const { rerender } = render(<Results result={null} tactics={[]} loading={false} error="Az elemzés nem sikerült" />)
    expect(screen.getByRole('alert').textContent).toContain('nem sikerült')
    rerender(<Results result={null} tactics={[]} loading={false} error={null} />)
    expect(screen.getByText(/Adj meg legalább egy megfigyelt technikát/)).toBeTruthy()
  })

  it('tells what an edit changed and marks the new rows and graph nodes', () => {
    const step = (id: string, phase: 'next' | 'missed'): Candidate => ({
      technique_id: id, name: id, probability: 0.3, lift: 1, phase, tactic_orders: [], supporting_patterns: [], description: '', explanation: [],
    })
    const before: Shown = {
      input: { observed: [{ technique_id: 'T1566.001', confidence: 1 }], environment: [] },
      result: { ...EMPTY_RESULT, next_steps: [step('T1105', 'next')] },
    }
    const input = { observed: [...before.input.observed, { technique_id: 'T1059.001', confidence: 1 }], environment: [] }
    const result: AnalyzeResponse = {
      ...EMPTY_RESULT,
      observed: [
        { id: 'T1566.001', name: 'Spearphishing Attachment', parent: 'T1566', tactic_orders: [2], platforms: [], description: '' },
        { id: 'T1059.001', name: 'PowerShell', parent: 'T1059', tactic_orders: [3], platforms: [], description: '' },
      ],
      next_steps: [step('T1105', 'next'), step('T1082', 'next')],
    }
    const change = diffAnalysis(before, input, result)
    render(<Results result={result} tactics={[]} loading={false} error={null} change={change} />)

    expect(screen.getByRole('status').textContent).toBe(
      'Frissítve: + T1059.001 hozzáadva · 1 új jelölt a rangsorban.',
    )
    const rows = screen.getAllByRole('row').filter((row) => row.classList.contains('fresh'))
    expect(rows.map((row) => row.textContent)).toEqual([expect.stringContaining('T1082')])
    expect(rows[0].textContent).toContain('új')
    expect(screen.getByTestId('graph').textContent).toBe('T1059.001,T1082')
  })

  it('reports the first analysis without highlighting anything', () => {
    const result = { ...EMPTY_RESULT, next_steps: [] }
    render(<Results result={result} tactics={[]} loading={false} error={null} change={diffAnalysis(null, { observed: [], environment: [] }, result)} />)
    expect(screen.getByRole('status').textContent).toBe('Elemzés kész: 0 megfigyelt technika.')
    expect(screen.getByTestId('graph').textContent).toBe('')
  })
})

const EMPTY_RESULT: AnalyzeResponse = { observed: [], similar_patterns: [], next_steps: [], missed_steps: [], mitigations: [] }
