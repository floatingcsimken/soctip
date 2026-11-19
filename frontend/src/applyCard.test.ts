import { describe, expect, it } from 'vitest'

import { applyCard, yamlScalar } from './applyCard'
import type { ApplyStep, MitigationScore } from './types'

const STEP: ApplyStep = {
  technique_id: 'T1558.003',
  name: 'Kerberoasting',
  probability: 0.34,
  phase: 'next',
  platforms: ['Windows'],
  guidance: 'Enable AES Kerberos encryption (or another stronger encryption algorithm), rather than RC4, where possible.',
  references: ['AdSecurity Cracking Kerberos Dec 2015'],
}

function mitigation(...apply: ApplyStep[]): MitigationScore {
  return {
    id: 'M1041', name: 'Encrypt Sensitive Information', description: '', coverage: 0.34,
    covered_techniques: apply.map((s) => s.technique_id), explanation: '', apply,
  }
}

describe('applyCard', () => {
  it('lays out one step as a Sigma-like YAML document', () => {
    expect(applyCard(mitigation(STEP))).toBe(
      [
        'mitigation: M1041 Encrypt Sensitive Information',
        'technique: T1558.003 Kerberoasting',
        'probability: 34%',
        'phase: next',
        'platforms: [Windows]',
        'guidance: >-',
        '  Enable AES Kerberos encryption (or another stronger encryption algorithm),',
        '  rather than RC4, where possible.',
        'references:',
        '  - AdSecurity Cracking Kerberos Dec 2015',
      ].join('\n'),
    )
  })

  it('leaves out the fields without data and separates the steps', () => {
    const bare: ApplyStep = { ...STEP, technique_id: 'T1', name: 'One', platforms: [], guidance: '', references: [] }
    const card = applyCard(mitigation(STEP, bare))
    const [, second] = card.split('\n---\n')
    expect(second).toBe('mitigation: M1041 Encrypt Sensitive Information\ntechnique: T1 One\nprobability: 34%\nphase: next')
  })

  it('keeps paragraphs apart in the folded guidance', () => {
    const card = applyCard(mitigation({ ...STEP, guidance: 'First part.\n\nSecond part.' }))
    expect(card).toContain('guidance: >-\n  First part.\n\n  Second part.')
  })

  it('quotes a scalar only when YAML would misread it', () => {
    expect(yamlScalar('Network Devices')).toBe('Network Devices')
    expect(yamlScalar('Note: read this')).toBe('"Note: read this"')
    expect(yamlScalar('- dash first')).toBe('"- dash first"')
    expect(yamlScalar('A, B', true)).toBe('"A, B"')
    expect(yamlScalar('A, B')).toBe('A, B')
  })
})
