import { describe, expect, it } from 'vitest'

import { splitLines } from './api'

describe('splitLines', () => {
  it('keeps an unfinished line for the next chunk', () => {
    expect(splitLines('{"stage":"search"}\n{"res')).toEqual({ lines: ['{"stage":"search"}'], rest: '{"res' })
    expect(splitLines('a\n\nb\n')).toEqual({ lines: ['a', 'b'], rest: '' })
  })
})
