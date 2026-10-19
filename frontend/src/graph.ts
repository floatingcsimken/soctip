import type { AnalyzeResponse, Candidate, Tactic } from './types'

/**
 * Kill-chain layout: one column per tactic that occurs (in ATT&CK order), observed
 * techniques on top, then likely next steps, then likely missed steps; the most
 * important mitigations in a row below, under the (next or missed) steps they block.
 */

export type NodeKind = 'tactic' | 'observed' | 'next' | 'missed' | 'mitigation'

export interface GraphNode {
  id: string
  kind: NodeKind
  label: string
  x: number
  y: number
  probability?: number
  critical?: boolean
}

export interface GraphEdge {
  id: string
  source: string
  target: string
}

export interface GraphLimits {
  next: number
  missed: number
  mitigations: number
  critical: number
}

export const DEFAULT_LIMITS: GraphLimits = { next: 8, missed: 5, mitigations: 5, critical: 3 }

const COLUMN_WIDTH = 190
const ROW_HEIGHT = 80
const HEADER_Y = -90
const MITIGATION_GAP = 140
const MIN_MITIGATION_SPACING = 170

export function buildGraph(
  analysis: AnalyzeResponse,
  tactics: Tactic[],
  limits: GraphLimits = DEFAULT_LIMITS,
): { nodes: GraphNode[]; edges: GraphEdge[] } {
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
    label: tactics.find((t) => t.order === order)?.name ?? `Taktika ${order}`,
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

  // Mitigations below the steps they block (coverage counts next and missed steps alike),
  // spread so labels do not overlap
  const position = new Map(nodes.map((n) => [n.id, n]))
  const bottom = Math.max(0, ...nodes.map((n) => n.y)) + MITIGATION_GAP
  const shownSteps = new Set([...next, ...missed].map((c) => c.technique_id))
  const edges: GraphEdge[] = []
  const mitigations = analysis.mitigations
    .slice(0, limits.mitigations)
    .map((m, index) => {
      const blocked = m.covered_techniques.filter((t) => shownSteps.has(t))
      const xs = blocked.map((t) => position.get(t)!.x)
      for (const t of blocked) edges.push({ id: `${m.id}->${t}`, source: m.id, target: t })
      return {
        id: m.id,
        kind: 'mitigation' as const,
        label: `${m.name}\n${m.id}`,
        x: xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0,
        y: bottom,
        critical: index < limits.critical,
      }
    })
    .sort((a, b) => a.x - b.x)
  for (let i = 1; i < mitigations.length; i++) {
    mitigations[i].x = Math.max(mitigations[i].x, mitigations[i - 1].x + MIN_MITIGATION_SPACING)
  }
  nodes.push(...mitigations)

  return { nodes, edges }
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

/** Link to the official ATT&CK page of a technique (T1059.001) or mitigation (M1026). */
export function attackUrl(id: string): string {
  if (id.startsWith('M')) return `https://attack.mitre.org/mitigations/${id}/`
  return `https://attack.mitre.org/techniques/${id.replace('.', '/')}/`
}
