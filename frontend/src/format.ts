const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 0 })
const oneDecimal = new Intl.NumberFormat('en-US', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
})

export const formatProbability = (p: number) => percent.format(p)

/** "2.1×": how many times more likely than on average. */
export const formatLift = (lift: number) => `${oneDecimal.format(lift)}×`

/** Expected number of likely attacker steps (next and missed) a mitigation blocks. */
export const formatCoverage = (coverage: number) => oneDecimal.format(coverage)

export function formatSupport(names: string[], shown = 3): string {
  if (names.length <= shown) return names.join(', ')
  return `${names.slice(0, shown).join(', ')} and ${names.length - shown} more`
}
