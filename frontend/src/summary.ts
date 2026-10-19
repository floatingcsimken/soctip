import { formatProbability } from './format'
import type { AnalyzeResponse, Tactic } from './types'

export interface SummaryItem {
  label: string
  value: string
  id?: string // technique or mitigation ID, shown next to the value
}

/**
 * The most important facts of an analysis in one line. Data only, no generated text:
 * the latest observed tactic, the top next step, the top probably missed step and
 * the most important defence point.
 */
export function summarize(analysis: AnalyzeResponse, tactics: Tactic[]): SummaryItem[] {
  const items: SummaryItem[] = []
  const current = Math.max(-1, ...analysis.observed.flatMap((t) => t.tactic_orders))
  const tactic = tactics.find((t) => t.order === current)
  if (tactic) items.push({ label: 'Jelenlegi fázis', value: tactic.name })

  const [next] = analysis.next_steps
  if (next) {
    items.push({
      label: 'Legvalószínűbb következő lépés',
      value: `${next.name} (${formatProbability(next.probability)})`,
      id: next.technique_id,
    })
  }
  const [missed] = analysis.missed_steps
  if (missed) {
    items.push({
      label: 'Valószínűleg nem látott',
      value: `${missed.name} (${formatProbability(missed.probability)})`,
      id: missed.technique_id,
    })
  }
  const [mitigation] = analysis.mitigations
  if (mitigation) items.push({ label: 'Legfontosabb védekezési pont', value: mitigation.name, id: mitigation.id })
  return items
}
