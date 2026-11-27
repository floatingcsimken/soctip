import { formatProbability } from './format'
import type { AnalyzeResponse } from './types'

export interface SummaryItem {
  label: string
  value: string
  id?: string // technique or mitigation ID, shown next to the value
  kind: 'next' | 'defence'
}

/**
 * The most important facts of an analysis in one line. Data only, no generated text:
 * the top next step and the most important defence point.
 */
export function summarize(analysis: AnalyzeResponse): SummaryItem[] {
  const items: SummaryItem[] = []

  const [next] = analysis.next_steps
  if (next) {
    items.push({
      label: 'Most likely next step',
      value: `${next.name} (${formatProbability(next.probability)})`,
      id: next.technique_id,
      kind: 'next',
    })
  }
  const [mitigation] = analysis.mitigations
  if (mitigation) items.push({ label: 'Top defence point', value: mitigation.name, id: mitigation.id, kind: 'defence' })
  return items
}
