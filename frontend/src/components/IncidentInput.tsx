import { useEffect, useRef, useState } from 'react'

import { ApiError, api } from '../api'
import type { ExtractResponse } from '../types'

interface Props {
  onExtracted: (result: ExtractResponse) => void
}

export function IncidentInput({ onExtracted }: Props) {
  const [text, setText] = useState('')
  const [running, setRunning] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const controller = useRef<AbortController | null>(null)

  // The local model runs on CPU and takes about a minute: show that it is working
  useEffect(() => {
    if (!running) return
    const started = Date.now()
    const timer = setInterval(() => setElapsed(Math.round((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [running])

  async function extract() {
    controller.current = new AbortController()
    setRunning(true)
    setElapsed(0)
    setError(null)
    try {
      onExtracted(await api.extract(text, controller.current.signal))
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) setError(describeError(e))
    } finally {
      setRunning(false)
    }
  }

  return (
    <section className="card">
      <h2>1. Incidens leírása</h2>
      <p className="muted small">
        Másolj be egy logot vagy riasztást, vagy írd le a saját szavaiddal, mit látsz. Magyarul is
        lehet.
      </p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={6}
        placeholder="Pl.: Egy nem adminisztrátori fiók SPN információkat kérdezett le az Active Directoryból…"
      />
      <div className="row">
        <button type="button" disabled={!text.trim() || running} onClick={extract}>
          Technikák felismerése
        </button>
        {running && (
          <>
            <span className="muted small" role="status">
              Felismerés folyamatban… {elapsed} s (lokális modell, kb. 1 perc)
            </span>
            <button type="button" className="secondary" onClick={() => controller.current?.abort()}>
              Mégse
            </button>
          </>
        )}
      </div>
      {error && <p className="error">{error}</p>}
    </section>
  )
}

function describeError(error: unknown): string {
  if (error instanceof ApiError && error.status === 503) {
    return 'A felismerés most nem elérhető (fut az Ollama?). A technikákat lent kézzel is felveheted.'
  }
  return `A felismerés nem sikerült: ${error instanceof Error ? error.message : String(error)}`
}
