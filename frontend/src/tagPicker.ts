import type { Tactic, Technique } from './types'

/** An ATT&CK tag of the alert: a technique (T…) or a tactic (TA…). */
export interface AlertTag {
  id: string
  label: string
}

const byName = (a: Technique, b: Technique) => a.name.localeCompare(b.name, 'en')

/** Name first, so that typing a letter on the closed <select> jumps to the name. */
export function optionLabel(item: { id: string; name: string }): string {
  return `${item.name} (${item.id})`
}

/** Top-level techniques, optionally only those of one tactic, by name. */
export function parentTechniques(catalog: Technique[], tacticOrder: number | null): Technique[] {
  return catalog
    .filter((t) => t.parent === null && (tacticOrder === null || t.tactic_orders.includes(tacticOrder)))
    .sort(byName)
}

export function subTechniques(catalog: Technique[], parent: string): Technique[] {
  return catalog.filter((t) => t.parent === parent).sort(byName)
}

export function techniqueTag(technique: Technique): AlertTag {
  return { id: technique.id, label: technique.name }
}

export function tacticTag(tactic: Tactic): AlertTag {
  return { id: tactic.id, label: tactic.name }
}

/** Adds the tag once; the order of selection is kept. */
export function addTag(tags: AlertTag[], tag: AlertTag): AlertTag[] {
  return tags.some((t) => t.id === tag.id) ? tags : [...tags, tag]
}

export function removeTag(tags: AlertTag[], id: string): AlertTag[] {
  return tags.filter((t) => t.id !== id)
}

/** The format detection rules use (Sigma: attack.t1059.001), as /api/extract reads it. */
export function tagsText(tags: AlertTag[]): string {
  return tags.map((t) => `attack.${t.id.toLowerCase()}`).join(' ')
}
