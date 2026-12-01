import { useEffect, useState } from 'react'

import { api } from './api'
import { Incident } from './components/Incident'
import { StartupScreen } from './components/StartupScreen'
import type { Tactic } from './types'
import { useBackendHealth } from './useBackendHealth'

export default function App() {
  const [tactics, setTactics] = useState<Tactic[]>([])
  // A new incident is a new mount of <Incident>: its whole state starts over
  const [session, setSession] = useState(0)
  const [work, setWork] = useState(false)
  // The backend may still be loading (the first start builds the search index)
  const health = useBackendHealth()
  const ready = health?.status === 'ok'

  useEffect(() => {
    if (ready) api.tactics().then(setTactics).catch(() => setTactics([]))
  }, [ready])

  function newIncident() {
    if (work && !window.confirm('Start a new incident? The current input and results will be cleared.')) return
    setSession((s) => s + 1) // also stops a running extraction (the input unmounts)
  }

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">
          <svg className="brand-mark" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 2 4 5v6c0 5 3.4 9.4 8 11 4.6-1.6 8-6 8-11V5l-8-3Z" />
            <path className="brand-check" d="m8.5 12 2.5 2.5 4.5-5" />
          </svg>
          <div>
            <h1>SOC TIP</h1>
            <p className="muted small">
              Incident analysis based on MITRE ATT&amp;CK: what may have happened, what may come next, and where to
              defend.
            </p>
          </div>
        </div>
        <button type="button" className="secondary" onClick={newIncident}>
          New incident
        </button>
      </header>
      {ready ? (
        <Incident key={session} tactics={tactics} onWorkChange={setWork} onRestart={() => setSession((s) => s + 1)} />
      ) : (
        health !== undefined && (
          <div className="layout">
            <StartupScreen health={health} />
          </div>
        )
      )}
    </div>
  )
}
