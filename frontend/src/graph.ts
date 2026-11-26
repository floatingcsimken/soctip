import type { AnalyzeResponse, Candidate, Tactic } from './types'

/**
 * Kill-chain layout: one column per tactic that occurs (in ATT&CK order), observed
 * techniques on top, then likely next steps, then likely missed steps.
 */

export type NodeKind = 'tactic' | 'observed' | 'next' | 'missed'

export interface GraphNode {
  id: string
  kind: NodeKind
  label: string
  x: number
  y: number
  probability?: number
}

export interface GraphLimits {
  next: number
  missed: number
}

export const DEFAULT_LIMITS: GraphLimits = { next: 8, missed: 5 }

/**
 * The node whose details are shown after a click: the clicked node, unless it is the one
 * already shown (a second click closes the details). A click on the background (null)
 * closes them too.
 */
export function nextSelection(current: string | null, clicked: string | null): string | null {
  return clicked === current ? null : clicked
}

const COLUMN_WIDTH = 190
const ROW_HEIGHT = 80
const HEADER_Y = -90

export function buildGraph(
  analysis: AnalyzeResponse,
  tactics: Tactic[],
  limits: GraphLimits = DEFAULT_LIMITS,
): GraphNode[] {
  const current = Math.max(-1, ...analysis.observed.flatMap((t) => t.tactic_orders))
  const next = analysis.next_steps.slice(0, limits.next)
  const missed = analysis.missed_steps.slice(0, limits.missed)

  const placed: { id: string; kind: NodeKind; label: string; order: number; probability?: number }[] = [
    ...analysis.observed.map((t) => ({
      id: t.id,
      kind: 'observed' as const,
      label: `${t.name}\n${t.id}`,
      order: Math.max(...t.tactic_orders, 0),
    })),
    ...next.map((c) => candidateEntry(c, 'next', nextOrder(c, current))),
    ...missed.map((c) => candidateEntry(c, 'missed', missedOrder(c, current))),
  ]

  // Columns only for tactics that actually occur, in kill-chain order
  const orders = [...new Set(placed.map((p) => p.order))].sort((a, b) => a - b)
  const column = new Map(orders.map((order, index) => [order, index]))
  const rows = new Map<number, number>()

  const nodes: GraphNode[] = orders.map((order) => ({
    id: `tactic-${order}`,
    kind: 'tactic',
    label: tactics.find((t) => t.order === order)?.name ?? `Tactic ${order}`,
    x: column.get(order)! * COLUMN_WIDTH,
    y: HEADER_Y,
  }))
  for (const p of placed) {
    const row = rows.get(p.order) ?? 0
    rows.set(p.order, row + 1)
    nodes.push({
      id: p.id,
      kind: p.kind,
      label: p.label,
      probability: p.probability,
      x: column.get(p.order)! * COLUMN_WIDTH,
      y: row * ROW_HEIGHT,
    })
  }

  return nodes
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
