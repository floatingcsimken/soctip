const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 0 })
const oneDecimal = new Intl.NumberFormat('en-US', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
})

export const formatProbability = (p: number) => percent.format(p)

/** "2.1×": how many times more likely than on average. */
export const formatLift = (lift: number) => `${oneDecimal.format(lift)}×`

export interface Specificity {
  /** Short label for the table column "Specific to this case" */
  label: string
  /** The same in a sentence without the column header (graph details) */
  phrase: string
  /** Worth the analyst's attention: far more common here than among known attackers */
  distinctive: boolean
}

/**
 * What the lift says in words: how specific a technique is to this incident compared
 * with how often known attackers use it. A lift of 0 means no known attacker has the
 * technique, so there is no usual frequency to compare to. The bands are mirrored in the
 * backend's explanation (backend/app/explain.py, _estimate_sentence): change them together.
 */
export function specificity(lift: number): Specificity {
  if (lift <= 0) return { label: 'no baseline', phrase: 'no known attacker uses it', distinctive: false }
  if (lift >= 2) return { label: 'highly specific', phrase: 'highly specific to this case', distinctive: true }
  if (lift >= 1.25) return { label: 'somewhat specific', phrase: 'somewhat specific to this case', distinctive: false }
  if (lift >= 0.8) return { label: 'generic', phrase: 'generic', distinctive: false }
  return { label: 'atypical here', phrase: 'atypical for this case', distinctive: false }
}

/** Tooltip with the exact number behind the label. */
export const specificityTitle = (lift: number) =>
  lift > 0
    ? `${formatLift(lift)} its usual frequency among known attackers`
    : 'No known attacker uses this technique, so there is no usual frequency to compare to'

/** Expected number of likely attacker steps (next and missed) a mitigation blocks. */
export const formatCoverage = (coverage: number) => oneDecimal.format(coverage)

export function formatSupport(names: string[], shown = 3): string {
  if (names.length <= shown) return names.join(', ')
  return `${names.slice(0, shown).join(', ')} and ${names.length - shown} more`
}
