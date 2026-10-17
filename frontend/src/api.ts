import type { AnalyzeResponse, ExplainResponse, ExtractResponse, Tactic, Technique } from './types'

export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(typeof detail === 'string' ? detail : `HTTP ${status}`)
    this.status = status
    this.detail = detail
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, body?.detail)
  }
  return response.json() as Promise<T>
}

export const api = {
  extract: (text: string, signal?: AbortSignal) =>
    request<ExtractResponse>('/api/extract', {
      method: 'POST',
      body: JSON.stringify({ text }),
      signal,
    }),

  analyze: (
    observed: { technique_id: string; confidence: number }[],
    platforms: string[],
    signal?: AbortSignal,
  ) =>
    request<AnalyzeResponse>('/api/analyze', {
      method: 'POST',
      body: JSON.stringify({ observed, platforms }),
      signal,
    }),

  explain: (
    observed: { technique_id: string; confidence: number }[],
    platforms: string[],
    signal?: AbortSignal,
  ) =>
    request<ExplainResponse>('/api/explain', {
      method: 'POST',
      body: JSON.stringify({ observed, platforms }),
      signal,
    }),

  searchTechniques:(query: string, signal?: AbortSignal) =>
    request<Technique[]>(`/api/techniques?q=${encodeURIComponent(query)}&limit=12`, { signal }),

  platforms: () => request<string[]>('/api/platforms'),

  tactics: () => request<Tactic[]>('/api/tactics'),
}
