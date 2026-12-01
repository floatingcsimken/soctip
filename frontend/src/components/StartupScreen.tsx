import { startupView } from '../startup'
import type { Health } from '../types'

/** Shown instead of the incident while the backend loads (e.g. builds the search index). */
export function StartupScreen({ health }: { health: Health | null }) {
  const view = startupView(health)
  return (
    <section className="card startup" role="status" aria-live="polite">
      <h2>{view.title}</h2>
      <p className="muted">{view.detail}</p>
      {view.fraction !== null && (
        <progress className="startup-progress" max={1} value={view.fraction} aria-label="Search index progress" />
      )}
    </section>
  )
}
