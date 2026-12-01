import type { Health } from './types'

/** What the start screen says while the backend is not ready yet. */
export interface StartupView {
  title: string
  detail: string
  /** 0..1 while the search index is being built, otherwise null */
  fraction: number | null
}

/** "about 55 min", "about 3 min", "less than a minute" */
export function formatEta(seconds: number): string {
  if (seconds < 60) return 'less than a minute'
  const minutes = Math.round(seconds / 60)
  if (minutes < 90) return `about ${minutes} min`
  const hours = Math.floor(minutes / 60)
  return `about ${hours} h ${minutes - hours * 60} min`
}

/**
 * The start screen's text. health is null when the backend did not answer at all
 * (not started yet, or still starting); then the screen asks to wait or to start it.
 */
export function startupView(health: Health | null): StartupView {
  if (health === null) {
    return {
      title: 'Waiting for the backend',
      detail: 'The backend is not reachable yet. If it does not start, check that it runs (npm run start).',
      fraction: null,
    }
  }
  if (health.status === 'error') {
    return {
      title: 'The backend could not start',
      detail: `${health.error ?? 'Unknown error'}. See backend/logs/soctip.log, then restart the backend.`,
      fraction: null,
    }
  }
  if (health.stage === 'index' && health.total) {
    const done = health.done ?? 0
    const eta = health.eta_seconds != null ? `, ${formatEta(health.eta_seconds)} left` : ''
    return {
      title: 'Building the search index',
      detail:
        `${done} / ${health.total} documents embedded${eta}. This happens only on the first start ` +
        '(or after the embedding model changes); the interface becomes usable afterwards.',
      fraction: done / health.total,
    }
  }
  return {
    title: 'Starting the backend',
    detail: 'Loading ATT&CK, the incidents and the search index. This takes a few seconds.',
    fraction: null,
  }
}
