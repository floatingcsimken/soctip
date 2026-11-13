import type { ModelOption } from './types'

export const LOCAL_MODEL = 'local'
const STORAGE_KEY = 'soctip.model'

/** The wanted model if it can be used now, otherwise the local one. */
export function usableModel(options: ModelOption[], wanted: string | null): string {
  return options.some((o) => o.id === wanted && o.available) ? (wanted as string) : LOCAL_MODEL
}

// The choice is remembered in this browser only; storage may be blocked (private mode)
export function loadModelChoice(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

export function saveModelChoice(id: string): void {
  try {
    localStorage.setItem(STORAGE_KEY, id)
  } catch {
    // not remembered: harmless
  }
}
