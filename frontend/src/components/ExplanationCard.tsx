import { useEffect, useRef, useState } from 'react'

import { ApiError, api } from '../api'
import type { ExplainResponse } from '../types'

interface Props {
  observed: { technique_id: string; confidence: number }[]
  platforms: string[]
}

/** On demand: the local model needs about a minute on CPU. Remounted when the input changes. */
export function ExplanationCard({ observed, platforms }: Props) {
  const [explanation, setExplanation] = useState<ExplainResponse | null>(null)
  const [running, setRunning] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const controller = useRef<AbortController | null>(null)

  useEffect(() => {
    if (!running) return
    const started = Date.now()
    const timer = setInterval(() => setElapsed(Math.round((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [running])

  useEffect(() => () => controller.current?.abort(), [])

  async function explain() {
    controller.current = new AbortController()
    setRunning(true)
    setElapsed(0)
    setError(null)
    try {
      setExplanation(await api.explain(observed, platforms, controller.current.signal))
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError') return
      setError(
        e instanceof ApiError && e.status === 503
          ? 'A magyarázat most nem elérhető (fut az Ollama?).'
          : `A magyarázat nem sikerült: ${e instanceof Error ? e.message : String(e)}`,
      )
    } finally {
      setRunning(false)
    }
  }

  return (
    <section className="card">
      <h2>Magyarázat</h2>
      {!explanation && (
        <>
          <p className="muted small">
            A nyelvi modell összefoglalja az elemzést és teendőket javasol – kizárólag a fenti eredményekre
            támaszkodva.
          </p>
          <div className="row">
            <button type="button" onClick={explain} disabled={running}>
              Magyarázat kérése
            </button>
            {running && (
              <span className="muted small" role="status">
                Készül… {elapsed} s (lokális modell, kb. 1 perc)
              </span>
            )}
          </div>
        </>
      )}
      {error && <p className="error">{error}</p>}
      {explanation && (
        <div className="explanation">
          <p>{explanation.summary}</p>
          {explanation.next_steps.length > 0 && (
            <>
              <h3>Mire figyelj</h3>
              <ul>
                {explanation.next_steps.map((s) => (
                  <li key={s.technique_id}>
                    <strong>
                      <span className="tid">{s.technique_id}</span> {s.name}:
                    </strong>{' '}
                    {s.why}
                  </li>
                ))}
              </ul>
            </>
          )}
          {explanation.actions.length > 0 && (
            <>
              <h3>Teendők</h3>
              <ol>
                {explanation.actions.map((a) => (
                  <li key={a.mitigation_id}>
                    <strong>
                      <span className="tid">{a.mitigation_id}</span> {a.name}:
                    </strong>{' '}
                    {a.action}
                  </li>
                ))}
              </ol>
            </>
          )}
          {explanation.caveats && <p className="muted small">⚠ {explanation.caveats}</p>}
          {explanation.dropped_items > 0 && (
            <p className="warning small">
              A modell {explanation.dropped_items} olyan tételt is írt, amely nem szerepelt az elemzésben – ezeket
              kiszűrtük.
            </p>
          )}
          <details className="small">
            <summary>Mire alapozta? (a modellnek átadott adatok)</summary>
            <pre className="context">{explanation.context}</pre>
          </details>
          <p className="muted small">Gépi összefoglaló – a döntés előtt ellenőrizd a fenti adatokat.</p>
        </div>
      )}
    </section>
  )
}
