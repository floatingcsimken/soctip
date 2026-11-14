import type { EnvironmentItem } from './types'

const STORAGE_KEY = 'soctip.environment'

export interface EnvironmentGroup {
  label: string
  items: EnvironmentItem[]
}

/** The catalog's groups, in the order the backend lists them. */
export function groupItems(items: EnvironmentItem[]): EnvironmentGroup[] {
  const groups: EnvironmentGroup[] = []
  for (const item of items) {
    const group = groups.find((g) => g.label === item.group)
    if (group) group.items.push(item)
    else groups.push({ label: item.group, items: [item] })
  }
  return groups
}

/** The ATT&CK platforms the selection filters for, sorted: shown under the picker. */
export function selectedPlatforms(items: EnvironmentItem[], selected: string[]): string[] {
  const platforms = new Set(items.filter((i) => selected.includes(i.id)).flatMap((i) => i.platforms))
  return [...platforms].sort()
}

export function toggle(selected: string[], id: string): string[] {
  return selected.includes(id) ? selected.filter((s) => s !== id) : [...selected, id]
}

/** The remembered choice without the IDs the catalog no longer has. */
export function knownSelection(items: EnvironmentItem[], remembered: string[]): string[] {
  return remembered.filter((id) => items.some((i) => i.id === id))
}

// Remembered in this browser only; storage may be blocked (private mode)
export function loadEnvironment(): string[] {
  try {
    const value = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]')
    return Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : []
  } catch {
    return []
  }
}

export function saveEnvironment(selected: string[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(selected))
  } catch {
    // not remembered: harmless
  }
}
