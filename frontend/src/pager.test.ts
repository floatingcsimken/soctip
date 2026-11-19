import { describe, expect, it } from 'vitest'

import { wrap } from './pager'

describe('wrap', () => {
  it('steps forward and back within the pages', () => {
    expect(wrap(0, 1, 3)).toBe(1)
    expect(wrap(2, -1, 3)).toBe(1)
  })

  it('wraps around at both ends', () => {
    expect(wrap(1, 1, 2)).toBe(0)
    expect(wrap(0, -1, 2)).toBe(1)
    expect(wrap(0, -4, 3)).toBe(2)
  })

  it('stays on the only page, and on none', () => {
    expect(wrap(0, 1, 1)).toBe(0)
    expect(wrap(0, 1, 0)).toBe(0)
  })
})
