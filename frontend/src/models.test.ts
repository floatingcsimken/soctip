import { describe, expect, it } from 'vitest'

import { LOCAL_MODEL, usableModel } from './models'
import type { ModelOption } from './types'

const option = (id: string, available: boolean): ModelOption => ({
  id,
  label: id,
  cloud: id !== LOCAL_MODEL,
  available,
  reason: available ? '' : 'nincs API-kulcs',
})

const OPTIONS = [option(LOCAL_MODEL, true), option('openrouter:a', true), option('openrouter:b', false)]

describe('usableModel', () => {
  it('keeps an available choice', () => {
    expect(usableModel(OPTIONS, 'openrouter:a')).toBe('openrouter:a')
  })

  it('falls back to the local model when the choice cannot be used or is unknown', () => {
    expect(usableModel(OPTIONS, 'openrouter:b')).toBe(LOCAL_MODEL) // e.g. the key was removed
    expect(usableModel(OPTIONS, 'openrouter:gone')).toBe(LOCAL_MODEL)
    expect(usableModel(OPTIONS, null)).toBe(LOCAL_MODEL)
  })
})
