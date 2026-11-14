import type {
  AnalyzeResponse,
  EnvironmentItem,
  ExtractEvent,
  ExtractResponse,
  ExtractStage,
  ModelOption,
  Tactic,
  Technique,
} from './types'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, detail: unknown) {
    super(describeDetail(status, detail))
    this.status = status
  }
}

/** FastAPI's error detail as one readable line: a string, validation errors, or an object. */
export function describeDetail(status: number, detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((d) => (d && typeof d === 'object' && 'msg' in d ? String((d as { msg: unknown }).msg) : ''))
      .filter(Boolean)
    if (messages.length) return messages.join('; ')
  }
  if (detail && typeof detail === 'object') return JSON.stringify(detail)
  return `HTTP ${status}`
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, body?.detail)
  }
  return response
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  return (await send(path, init)).json() as Promise<T>
}

/** Complete lines of newline-delimited JSON in buffer, and the unfinished rest. */
export function splitLines(buffer: string): { lines: string[]; rest: string } {
  const parts = buffer.split('\n')
  const rest = parts.pop() ?? ''
  return { lines: parts.filter((line) => line.trim()), rest }
}

/** Follows /api/extract/stream: onStage for every started step, then the result. */
async function extractWithProgress(
  input: { text: string; tags: string; model: string; environment: string[] },
  onStage: (stage: ExtractStage) => void,
  signal?: AbortSignal,
): Promise<ExtractResponse> {
  const response = await send('/api/extract/stream', {
    method: 'POST',
    body: JSON.stringify(input),
    signal,
  })
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  try {
    for (;;) {
      const { value, done } = await reader.read()
      // At the end, a last line without a newline still counts
      const { lines, rest } = done ? { lines: buffer.trim() ? [buffer] : [], rest: '' } : splitLines(buffer + value)
      buffer = rest
      for (const line of lines) {
        const result = handleEvent(parseEvent(line), onStage)
        if (result) return result
      }
      if (done) break
    }
  } finally {
    reader.cancel().catch(() => {}) // stop reading: the result is in, or something failed
  }
  throw new ApiError(500, 'A felismerés váratlanul megszakadt.')
}

function parseEvent(line: string): ExtractEvent {
  try {
    return JSON.parse(line) as ExtractEvent
  } catch {
    throw new ApiError(500, 'A felismerés hibás választ adott.')
  }
}

/** The result, if the event carries it; throws on an error event. */
export function handleEvent(event: ExtractEvent, onStage: (stage: ExtractStage) => void): ExtractResponse | null {
  if (event.stage) onStage(event.stage)
  if (event.error) {
    // "unavailable" is the model or index being down (503); anything else failed (500)
    throw new ApiError(event.error.startsWith('Technique extraction unavailable') ? 503 : 500, event.error)
  }
  return event.result ?? null
}

export const api = {
  extractWithProgress,

  analyze: (
    observed: { technique_id: string; confidence: number }[],
    environment: string[],
    signal?: AbortSignal,
  ) =>
    request<AnalyzeResponse>('/api/analyze', {
      method: 'POST',
      body: JSON.stringify({ observed, environment }),
      signal,
    }),

  searchTechniques: (query: string, signal?: AbortSignal) =>
    request<Technique[]>(`/api/techniques?q=${encodeURIComponent(query)}&limit=12`, { signal }),

  techniqueCatalog: () => request<Technique[]>('/api/techniques/catalog'),

  environments: () => request<EnvironmentItem[]>('/api/environments'),

  tactics: () => request<Tactic[]>('/api/tactics'),

  models: () => request<ModelOption[]>('/api/models'),
}
