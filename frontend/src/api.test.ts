import { describe, expect, it } from 'vitest'

import { ApiError, describeDetail, handleEvent, splitLines } from './api'
import type { ExtractResponse, ExtractStage } from './types'

describe('splitLines', () => {
  it('keeps an unfinished line for the next chunk', () => {
    expect(splitLines('{"stage":"search"}\n{"res')).toEqual({ lines: ['{"stage":"search"}'], rest: '{"res' })
    expect(splitLines('a\n\nb\n')).toEqual({ lines: ['a', 'b'], rest: '' })
  })
})

describe('describeDetail', () => {
  it('turns FastAPI validation errors into a readable line, not "HTTP 422"', () => {
    const detail = [{ loc: ['body', 'text'], msg: 'String should have at most 20000 characters' }]
    expect(describeDetail(422, detail)).toBe('String should have at most 20000 characters')
  })

  it('keeps strings, shows objects and falls back to the status', () => {
    expect(describeDetail(503, 'no model')).toBe('no model')
    expect(describeDetail(422, { unknown_environment: ['mainframe'] })).toBe('{"unknown_environment":["mainframe"]}')
    expect(describeDetail(500, null)).toBe('HTTP 500')
  })
})

describe('handleEvent', () => {
  const stages: ExtractStage[] = []

  it('reports the stage and returns the result when it arrives', () => {
    expect(handleEvent({ stage: 'search' }, (s) => stages.push(s))).toBeNull()
    expect(stages).toEqual(['search'])
    const result = { techniques: [] } as unknown as ExtractResponse
    expect(handleEvent({ result }, () => {})).toBe(result)
  })

  it('tells an unavailable model (503) from a failed extraction (500)', () => {
    const status = (error: string) => {
      try {
        handleEvent({ error }, () => {})
      } catch (e) {
        return (e as ApiError).status
      }
    }
    expect(status('Technique extraction unavailable: no embedding model')).toBe(503)
    expect(status('Technique extraction failed, see the backend log')).toBe(500)
  })
})
