// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { diffAnalysis, type Shown } from '../changes'
import type { AnalyzeResponse, Candidate, MitigationScore, ModelOption } from '../types'
import { IncidentInput } from './IncidentInput'
import { Hint } from './Hint'
import { KnownUsers } from './KnownUsers'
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
  { id: 'local', label: 'Local (qwen3:4b)', cloud: false, available: true, reason: '' },
  { id: 'openrouter:gemini', label: 'Gemini 3.8 Flash', cloud: true, available: true, reason: '' },
  { id: 'openrouter:opus', label: 'Claude Opus 5.5', cloud: true, available: false, reason: 'no API key' },
]

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('ModelPicker', () => {
  it('warns that the text leaves the machine only for a cloud model', () => {
    const { rerender } = render(<ModelPicker options={MODELS} value="local" onChange={() => {}} />)
    expect(screen.queryByText(/sent to the cloud provider/)).toBeNull()
    rerender(<ModelPicker options={MODELS} value="openrouter:gemini" onChange={() => {}} />)
    expect(screen.getByText(/sent to the cloud provider/)).toBeTruthy()
    // A model without its key cannot be chosen, and says why
    const opus = screen.getByRole('option', { name: /Claude Opus 5\.5 – no API key/ }) as HTMLOptionElement
    expect(opus.disabled).toBe(true)
  })

  it('cannot switch to cloud when no cloud model has a key', () => {
    const noKeys = MODELS.map((m) => (m.cloud ? { ...m, available: false, reason: 'no API key' } : m))
    render(<ModelPicker options={noKeys} value="local" onChange={() => {}} />)
    expect((screen.getByRole('radio', { name: 'Cloud' }) as HTMLInputElement).disabled).toBe(true)
    expect(screen.getByText(/No cloud model can be chosen now/)).toBeTruthy()
  })
})

describe('IncidentInput', () => {
  async function renderInput() {
    const { api } = await import('../api')
    render(<IncidentInput tactics={[]} onExtracted={() => {}} />)
    await waitFor(() => expect(api.models).toHaveBeenCalled())
    return api
  }

  it('does not warn about Hungarian text, only notes the translation', async () => {
    await renderInput()
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'A támadó letöltött egy fájlt.' } })
    expect(screen.queryByText(/This looks like Hungarian/)).toBeNull()
    expect(screen.getByText(/Hungarian text: the model translates it first/).className).toContain('muted')
    expect((screen.getByRole('button', { name: 'Extract techniques' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('takes longer text but does not send it until it is at most 500 characters', async () => {
    await renderInput()
    const button = () => screen.getByRole('button', { name: 'Extract techniques' }) as HTMLButtonElement
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'x'.repeat(503) } })
    expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toHaveLength(503) // not cut
    expect(button().disabled).toBe(true)
    expect(screen.getByText(/503 \/ 500 characters – 3 too many/)).toBeTruthy()
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'x'.repeat(500) } })
    expect(button().disabled).toBe(false)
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
    fireEvent.click(screen.getByRole('button', { name: 'Extract techniques' }))
    // The request carries the model
    expect(vi.mocked(api.extractWithProgress).mock.calls[0][0]).toMatchObject({ model: 'local' })

    // Nothing can be tagged while the extraction runs
    const tactic = () => screen.getByRole('combobox', { name: 'Tactic (filter)' }) as HTMLSelectElement
    expect(tactic().disabled).toBe(true)
    expect((screen.getByRole('button', { name: '+ Add' }) as HTMLButtonElement).disabled).toBe(true)
    expect(screen.queryByRole('button', { name: 'Add tactic' })).toBeNull()

    fireEvent.click(await screen.findByRole('button', { name: /Stop/ }))
    expect(signal?.aborted).toBe(true)
    await waitFor(() => expect(tactic().disabled).toBe(false))
    expect(await screen.findByText(/The model stopped too/)).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull() // a stop is no error
  })
})

describe('Results', () => {
  it('shows an error as an alert, and a hint without a result', () => {
    const { rerender } = render(<Results result={null} tactics={[]} loading={false} error="The analysis failed" />)
    expect(screen.getByRole('alert').textContent).toContain('failed')
    rerender(<Results result={null} tactics={[]} loading={false} error={null} />)
    expect(screen.getByText(/Add at least one observed technique/)).toBeTruthy()
  })

  it('tells what an edit changed and marks the new rows and graph nodes', () => {
    const step = (id: string, phase: 'next' | 'missed'): Candidate => ({
      technique_id: id, name: id, probability: 0.3, lift: 1, phase, tactic_orders: [], supporting_patterns: [], description: '', explanation: [],
    })
    const before: Shown = {
      input: { observed: [{ technique_id: 'T1566.001', confidence: 1 }] },
      result: { ...EMPTY_RESULT, next_steps: [step('T1105', 'next')] },
    }
    const input = { observed: [...before.input.observed, { technique_id: 'T1059.001', confidence: 1 }] }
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
      'Updated: + T1059.001 added · 1 new candidate in the ranking.',
    )
    const rows = screen.getAllByRole('row').filter((row) => row.classList.contains('fresh'))
    expect(rows.map((row) => row.textContent)).toEqual([expect.stringContaining('T1082')])
    expect(rows[0].textContent).toContain('new')
    expect(screen.getByTestId('graph').textContent).toBe('T1059.001,T1082')
  })

  it('reports the first analysis without highlighting anything', () => {
    const result = { ...EMPTY_RESULT, next_steps: [] }
    render(<Results result={result} tactics={[]} loading={false} error={null} change={diffAnalysis(null, { observed: [] }, result)} />)
    expect(screen.getByRole('status').textContent).toBe('Analysis done: 0 observed techniques.')
    expect(screen.getByTestId('graph').textContent).toBe('')
  })

  it('explains a candidate in points and keeps the MITRE ATT&CK text folded', () => {
    const candidate: Candidate = {
      technique_id: 'T1105', name: 'Ingress Tool Transfer', probability: 0.3, lift: 1, phase: 'next', tactic_orders: [],
      supporting_patterns: [], description: 'Adversaries may transfer tools.', explanation: ['May still be ahead.', 'Similar attackers use it.'],
    }
    render(<Results result={{ ...EMPTY_RESULT, next_steps: [candidate] }} tactics={[]} loading={false} error={null} />)
    fireEvent.click(screen.getByRole('button', { name: /T1105/ }))
    expect(screen.getByText('May still be ahead.').tagName).toBe('LI')
    expect(screen.getByText('Similar attackers use it.').tagName).toBe('LI')
    expect(screen.queryByRole('columnheader', { name: /Specific/ })).toBeNull()
    expect((screen.getByText('MITRE ATT&CK description').closest('details') as HTMLDetailsElement).open).toBe(false)
  })

  it('explains what the coverage of a mitigation adds up from', () => {
    const mitigation: MitigationScore = {
      id: 'M1026', name: 'Privileged Account Management', description: 'Manage privileged accounts.', coverage: 1.2,
      covered_techniques: ['T1059.001'], explanation: ['Can still prevent: T1059.001 PowerShell (60%).'], apply: [],
    }
    render(<Results result={{ ...EMPTY_RESULT, mitigations: [mitigation] }} tactics={[]} loading={false} error={null} />)
    expect(screen.getByText('Can still prevent: T1059.001 PowerShell (60%).').tagName).toBe('LI')
    expect(screen.getByText(/expected to stop 1\.2 likely steps/)).toBeTruthy()
    expect(screen.queryByText(/coverage/)).toBeNull()
    expect(screen.queryByText(/^Blocks:/)).toBeNull()
    expect(screen.queryByText('How to apply')).toBeNull() // no steps: nothing to show
    expect((screen.getByText('MITRE ATT&CK description').closest('details') as HTMLDetailsElement).open).toBe(false)
  })

  it('shows how to apply a mitigation, folded: the mitigation, the technique and the guidance', () => {
    const mitigation: MitigationScore = {
      id: 'M1041', name: 'Encrypt Sensitive Information', description: '', coverage: 0.3,
      covered_techniques: ['T1558.003'], explanation: [],
      apply: [
        {
          technique_id: 'T1558.003', name: 'Kerberoasting', guidance: 'Prefer AES over RC4.',
        },
        { technique_id: 'T1003', name: 'OS Credential Dumping', guidance: '' },
      ],
    }
    render(<Results result={{ ...EMPTY_RESULT, mitigations: [mitigation] }} tactics={[]} loading={false} error={null} />)
    fireEvent.click(screen.getByRole('button', { name: 'Defence points' }))
    expect((screen.getByText('How to apply').closest('details') as HTMLDetailsElement).open).toBe(false)
    const card = screen.getByText('How to apply').closest('details')!
    expect(card.textContent).toContain('M1041 Encrypt Sensitive Information')
    expect(screen.getByText('Prefer AES over RC4.').tagName).toBe('P')
    expect(screen.getAllByText('How to')).toHaveLength(1) // a step without guidance has none
    expect(card.textContent).not.toMatch(/YAML/)
  })

  it('pages under the graph from the next steps to the defence points and around', () => {
    render(<Results result={{ ...EMPTY_RESULT, next_steps: [CANDIDATE] }} tactics={[]} loading={false} error={null} />)
    const heading = () => screen.getByRole('heading', { level: 2 }).textContent
    expect(heading()).toMatch(/^Likely next steps 1 \/ 2/)
    fireEvent.click(screen.getByRole('button', { name: 'Next: Critical defence points' }))
    expect(heading()).toMatch(/^Critical defence points 2 \/ 2/)
    expect(screen.queryByRole('button', { name: /T1105/ })).toBeNull() // the other page is hidden
    fireEvent.click(screen.getByRole('button', { name: 'Next: Likely next steps' })) // wraps around
    expect(heading()).toMatch(/^Likely next steps/)
    fireEvent.keyDown(screen.getByRole('button', { name: /T1105/ }), { key: 'ArrowLeft' }) // and back
    expect(heading()).toMatch(/^Critical defence points/)
    expect(screen.getByText('Critical defence points, page 2 of 2').getAttribute('aria-live')).toBe('polite')
  })

  it('keeps what was opened on a page when paging away and back', () => {
    render(<Results result={{ ...EMPTY_RESULT, next_steps: [CANDIDATE] }} tactics={[]} loading={false} error={null} />)
    fireEvent.click(screen.getByRole('button', { name: /T1105/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Defence points' }))
    fireEvent.click(screen.getByRole('button', { name: 'Next steps' }))
    expect(screen.getByText('May still be ahead.')).toBeTruthy()
  })

  it('marks the next-steps page when it has new candidates and another page is shown', () => {
    const change = { first: false, added: [], removed: [], confidenceChanged: false, newCandidates: ['T1105'] }
    render(
      <Results result={{ ...EMPTY_RESULT, next_steps: [CANDIDATE] }} tactics={[]} loading={false} error={null} change={change} />,
    )
    const nextButton = () => screen.getByRole('button', { name: /^Next steps/ })
    expect(nextButton().textContent).toBe('Next steps') // shown: the rows carry the mark
    fireEvent.click(screen.getByRole('button', { name: 'Defence points' }))
    expect(nextButton().textContent).toBe('Next stepsnew')
  })
})

const EMPTY_RESULT: AnalyzeResponse = { observed: [], next_steps: [], missed_steps: [], mitigations: [] }

const CANDIDATE: Candidate = {
  technique_id: 'T1105', name: 'Ingress Tool Transfer', probability: 0.3, lift: 1, phase: 'next', tactic_orders: [],
  supporting_patterns: [], description: 'Adversaries may transfer tools.', explanation: ['May still be ahead.', 'Similar attackers use it.'],
}

describe('KnownUsers', () => {
  const patterns = [
    { id: 'G0119', name: 'Indrik Spider', url: 'https://example.org/report', source: 'Symantec WastedLocker June 2020' },
    { id: 'C0032', name: 'C0032', url: 'https://attack.mitre.org/campaigns/C0032/', source: '' },
    { id: 'G1', name: 'Group 1', url: '', source: '' },
    { id: 'G2', name: 'Group 2', url: '', source: '' },
  ]

  it('shows the first names and how many more, collapsed', () => {
    const { container } = render(<KnownUsers patterns={patterns} />)
    expect(container.querySelector('.known-users-summary')?.textContent).toBe('Indrik Spider, C0032, Group 1 +1 more ▾')
  })

  it('lists every attacker with its source, each linked where there is a URL', () => {
    render(<KnownUsers patterns={patterns} />)
    const list = screen.getByRole('list', { name: 'Known attackers', hidden: true })
    expect(list.querySelectorAll('li')).toHaveLength(4)
    const report = screen.getByRole('link', { name: 'Indrik Spider', hidden: true })
    expect(report.getAttribute('href')).toBe('https://example.org/report')
    expect(report.getAttribute('rel')).toBe('noopener noreferrer')
    expect(list.textContent).toContain('Indrik Spider · Symantec WastedLocker June 2020')
    expect(list.textContent).toContain('C0032 · MITRE ATT&CK')
    expect(list.textContent).toContain('Group 1 · no source')
    expect(screen.queryByRole('link', { name: 'Group 1', hidden: true })).toBeNull() // no URL: plain text
  })

  it('can be opened with the keyboard and renders nothing without attackers', () => {
    const { container } = render(<KnownUsers patterns={patterns} />)
    expect(container.querySelector('.known-users')?.getAttribute('tabindex')).toBe('0')
    cleanup()
    expect(render(<KnownUsers patterns={[]} />).container.textContent).toBe('')
  })
})

describe('Hint', () => {
  it('is a focusable "?" whose explanation is its accessible name and tooltip', () => {
    render(<Hint text="The sum of the scores." />)
    const hint = screen.getByRole('button', { name: 'Help: The sum of the scores.' })
    expect(hint.getAttribute('tabindex')).toBe('0')
    expect(screen.getByRole('tooltip', { hidden: true }).textContent).toBe('The sum of the scores.')
    expect(hint.className).toBe('hint')
  })

  it('opens leftwards at the right edge', () => {
    render(<Hint text="x" align="end" />)
    expect(screen.getByRole('button', { name: 'Help: x' }).className).toBe('hint hint-end')
  })
})
