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
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(typeof detail === 'string' ? detail : `HTTP ${status}`)
    this.status = status
    this.detail = detail
  }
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
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    const { lines, rest } = splitLines(buffer + value)
    buffer = rest
    for (const line of lines) {
      const event = JSON.parse(line) as ExtractEvent
      if (event.stage) onStage(event.stage)
      if (event.error) throw new ApiError(503, event.error)
      if (event.result) return event.result
    }
  }
  throw new ApiError(500, 'A felismerés váratlanul megszakadt.')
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
