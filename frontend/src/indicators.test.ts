import { describe, expect, it } from 'vitest'

import { forMitigation, forStep, mergeIndicators } from './indicators'
import type { Indicator } from './types'

const VALUES: Indicator[] = [
  { kind: 'ip', value: '185.220.101[.]4' },
  { kind: 'hash', value: '9f86d081884c7d659a2feaa0c55ad015' },
  { kind: 'account', value: 'CORP\\jdoe' },
  { kind: 'host', value: 'ws-0231.corp.local' },
]
const TACTICS = [
  { id: 'TA0002', name: 'Execution', order: 3 },
  { id: 'TA0006', name: 'Credential Access', order: 8 },
  { id: 'TA0008', name: 'Lateral Movement', order: 10 },
  { id: 'TA0011', name: 'Command and Control', order: 12 },
]

describe('incident values', () => {
  it('go to the steps whose tactics work with them', () => {
    expect(forStep(VALUES, [12], TACTICS).map((i) => i.kind)).toEqual(['ip']) // C2: addresses
    expect(forStep(VALUES, [3], TACTICS).map((i) => i.kind)).toEqual(['hash']) // execution: files
    expect(forStep(VALUES, [8], TACTICS).map((i) => i.kind)).toEqual(['account'])
    expect(forStep(VALUES, [10], TACTICS).map((i) => i.kind)).toEqual(['ip', 'account', 'host'])
    expect(forStep(VALUES, [99], TACTICS)).toEqual([]) // unknown tactic: nothing
  })

  it('go to the mitigations applied to them', () => {
    expect(forMitigation(VALUES, 'M1037').map((i) => i.kind)).toEqual(['ip']) // filter network traffic
    expect(forMitigation(VALUES, 'M1038').map((i) => i.kind)).toEqual(['hash']) // execution prevention
    expect(forMitigation(VALUES, 'M1026').map((i) => i.kind)).toEqual(['account'])
    expect(forMitigation(VALUES, 'M1047')).toEqual([]) // audit: no specific values
  })

  it('of several extractions add up, each once', () => {
    const more: Indicator[] = [{ kind: 'ip', value: '185.220.101[.]4' }, { kind: 'domain', value: 'evil.com' }]
    expect(mergeIndicators(VALUES.slice(0, 1), more)).toEqual([VALUES[0], more[1]])
  })
})
