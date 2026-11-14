import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, api } from './api'
import type { ExtractStage } from './types'

const INPUT = { text: 'x', tags: '', model: 'local', environment: [] }

/** A fetch whose answer arrives in exactly these chunks. */
function serve(chunks: string[], status = 200) {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(new TextEncoder().encode(chunk))
      controller.close()
    },
  })
  vi.stubGlobal('fetch', vi.fn(async () => new Response(body, { status })))
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('extractWithProgress', () => {
  it('follows the stages and returns the result, whatever the chunk boundaries', async () => {
    const result = { techniques: [], suggestions: [] }
    const stream = `{"stage":"decompose"}\n{"stage":"search"}\n{"result":${JSON.stringify(result)}}\n`
    serve([stream.slice(0, 7), stream.slice(7, 30), stream.slice(30)]) // split inside lines
    const stages: ExtractStage[] = []
    await expect(api.extractWithProgress(INPUT, (s) => stages.push(s))).resolves.toEqual(result)
    expect(stages).toEqual(['decompose', 'search'])
  })

  it('reads a last line that has no newline', async () => {
    serve(['{"stage":"search"}\n{"result":{"techniques":[]}}'])
    await expect(api.extractWithProgress(INPUT, () => {})).resolves.toEqual({ techniques: [] })
  })

  it('turns an error event into an ApiError with its meaning', async () => {
    serve(['{"stage":"decompose"}\n{"error":"Technique extraction unavailable: no model"}\n'])
    const error = await api.extractWithProgress(INPUT, () => {}).catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(503)
  })

  it('reports a stream that ends without a result', async () => {
    serve(['{"stage":"decompose"}\n'])
    await expect(api.extractWithProgress(INPUT, () => {})).rejects.toThrow('váratlanul megszakadt')
  })

  it('reports a broken line instead of a raw parse error', async () => {
    serve(['{"stage":\n'])
    await expect(api.extractWithProgress(INPUT, () => {})).rejects.toThrow('hibás választ')
  })

  it('shows the backend validation message of a rejected request', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        Response.json({ detail: [{ msg: 'String should have at most 20000 characters' }] }, { status: 422 }),
      ),
    )
    await expect(api.extractWithProgress(INPUT, () => {})).rejects.toThrow('at most 20000 characters')
  })
})
