import { useEffect, useState } from 'react'

import { api } from './api'
import type { Health } from './types'

const POLL_MS = 3000

/**
 * The backend's state: polls /api/health until it is ready. undefined before the first
 * answer, null while the backend does not answer at all.
 */
export function useBackendHealth(): Health | null | undefined {
  const [health, setHealth] = useState<Health | null | undefined>(undefined)

  useEffect(() => {
    let stopped = false
    let timer: ReturnType<typeof setTimeout> | undefined

    async function poll() {
      let next: Health | null
      try {
        next = await api.health()
      } catch {
        next = null // not started yet, or the dev server's proxy cannot reach it
      }
      if (stopped) return
      setHealth(next)
      if (next?.status !== 'ok') timer = setTimeout(poll, POLL_MS)
    }

    void poll()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [])

  return health
}
