import type { AnalyzeResponse, Candidate, Tactic } from './types'

/**
 * Matrix layout: one column per tactic that occurs (in the order of the ATT&CK Enterprise
 * matrix), observed techniques on top, then likely next steps, then likely missed steps.
 * A sub-technique sits right below its parent when both are in the same column.
 */

export type NodeKind = 'tactic' | 'observed' | 'next' | 'missed'

export interface GraphNode {
  id: string
  kind: NodeKind
  label: string
  x: number
  y: number
  /** Diameter of the dot (0 for a tactic header, which has its own shape). */
  size: number
  probability?: number
}

export interface GraphLimits {
  next: number
}

export const DEFAULT_LIMITS: GraphLimits = { next: 8 }

/**
 * The node whose details are shown after a click: the clicked node, unless it is the one
 * already shown (a second click closes the details). A click on the background (null)
 * closes them too.
 */
export function nextSelection(current: string | null, clicked: string | null): string | null {
  return clicked === current ? null : clicked
}

const COLUMN_WIDTH = 190
const HEADER_Y = -70
// The label under a dot: GraphView draws it with these, wrapped at LABEL_WIDTH
export const LABEL_WIDTH = 160
export const LABEL_FONT_SIZE = 12
const LINE_HEIGHT = 15
const CHAR_WIDTH = 6.6 // average at LABEL_FONT_SIZE: an estimate, so it errs on the wide side
const LABEL_MARGIN = 4
const GAP = 14 // between the end of a label and the next dot

/** Diameter of a dot: an observed one fixed, a candidate by its probability. */
function dotSize(kind: Exclude<NodeKind, 'tactic'>, probability = 0): number {
  if (kind === 'observed') return 32
  const [min, max] = kind === 'next' ? [16, 56] : [16, 44]
  return min + (max - min) * Math.min(1, Math.max(0, probability))
}

/** How many lines a label takes once wrapped at LABEL_WIDTH. */
export function labelLines(label: string): number {
  return label
    .split('\n')
    .reduce((lines, line) => lines + Math.max(1, Math.ceil((line.length * CHAR_WIDTH) / LABEL_WIDTH)), 0)
}

export function buildGraph(
  analysis: AnalyzeResponse,
  tactics: Tactic[],
  limits: GraphLimits = DEFAULT_LIMITS,
): GraphNode[] {
  const current = Math.max(-1, ...analysis.observed.flatMap((t) => t.tactic_orders))
  const next = analysis.next_steps.slice(0, limits.next)
  // The backend sends only the missed steps the graph shows; the table lists every next step
  const missed = analysis.missed_steps

  const placed: { id: string; kind: Exclude<NodeKind, 'tactic'>; label: string; order: number; probability?: number }[] = [
    ...analysis.observed.map((t) => ({
      id: t.id,
      kind: 'observed' as const,
      label: `${t.name}\n${t.id}`,
      order: Math.max(...t.tactic_orders, 0),
    })),
    ...next.map((c) => candidateEntry(c, 'next', nextOrder(c, current))),
    ...missed.map((c) => candidateEntry(c, 'missed', missedOrder(c, current))),
  ]

  // Columns only for tactics that actually occur, in the order of the matrix
  const orders = [...new Set(placed.map((p) => p.order))].sort((a, b) => a - b)
  const column = new Map(orders.map((order, index) => [order, index]))
  // Where the next dot of a column may start: below the previous dot and its whole label
  const bottoms = new Map<number, number>()

  const nodes: GraphNode[] = orders.map((order) => ({
    id: `tactic-${order}`,
    kind: 'tactic',
    label: tactics.find((t) => t.order === order)?.name ?? `Tactic ${order}`,
    x: column.get(order)! * COLUMN_WIDTH,
    y: HEADER_Y,
    size: 0,
  }))
  for (const p of withParents(placed)) {
    const size = dotSize(p.kind, p.probability)
    const top = bottoms.get(p.order) ?? 0
    const y = top + size / 2
    bottoms.set(p.order, y + size / 2 + LABEL_MARGIN + labelLines(p.label) * LINE_HEIGHT + GAP)
    nodes.push({
      id: p.id,
      kind: p.kind,
      label: p.label,
      probability: p.probability,
      size,
      x: column.get(p.order)! * COLUMN_WIDTH,
      y,
    })
  }

  return nodes
}

/**
 * The entries with every sub-technique moved right after its parent (or after the
 * parent's sub-techniques placed before it), when the parent is in the same column.
 * The rest keep their order, so a sub-technique added by an edit does not end up at the
 * bottom of its column.
 */
export function withParents<T extends { id: string; order: number }>(entries: T[]): T[] {
  const parentOf = (e: T) => {
    const parent = e.id.split('.')[0]
    return parent !== e.id && entries.some((p) => p.id === parent && p.order === e.order) ? parent : null
  }
  const children = new Map<string, T[]>()
  for (const e of entries) {
    const parent = parentOf(e)
    if (parent) children.set(`${parent}@${e.order}`, [...(children.get(`${parent}@${e.order}`) ?? []), e])
  }
  return entries
    .filter((e) => !parentOf(e))
    .flatMap((e) => [e, ...(children.get(`${e.id}@${e.order}`) ?? [])])
}

function candidateEntry(c: Candidate, kind: 'next' | 'missed', order: number) {
  return {
    id: c.technique_id,
    kind,
    label: `${c.name}\n${c.technique_id} · ${Math.round(c.probability * 100)}%`,
    order,
    probability: c.probability,
  }
}

/** A next step sits in its first tactic at or after the attacker's current one. */
function nextOrder(c: Candidate, current: number): number {
  const later = c.tactic_orders.filter((o) => o >= current)
  return Math.min(...(later.length ? later : c.tactic_orders), 99)
}

/** A missed step sits in its last tactic before the current one. */
function missedOrder(c: Candidate, current: number): number {
  const earlier = c.tactic_orders.filter((o) => o < current)
  return earlier.length ? Math.max(...earlier) : Math.min(...c.tactic_orders, 99)
}
