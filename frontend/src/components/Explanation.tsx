/** Why the system got to a result: English points filled from the computed evidence. */
export function Explanation({ lines }: { lines: string[] }) {
  if (lines.length === 0) return null
  return (
    <ul className="explanation small" lang="en">
      {lines.map((line, index) => (
        <li key={index}>{line}</li>
      ))}
    </ul>
  )
}
