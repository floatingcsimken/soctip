import { useEffect, useRef, useState } from 'react'

import { ApiError, api } from '../api'
import { type AlertTag, tagsText } from '../tagPicker'
import type { ExtractResponse, ExtractStage, Tactic } from '../types'
import { TagPicker } from './TagPicker'

interface Props {
  tactics: Tactic[]
  onExtracted: (result: ExtractResponse) => void
}

const STAGES: { stage: ExtractStage; label: string }[] = [
  { stage: 'decompose', label: 'Fordítás, lépésekre bontás' },
  { stage: 'search', label: 'Keresés a technikák között' },
  { stage: 'select', label: 'Kiválasztás' },
]

export function IncidentInput({ tactics, onExtracted }: Props) {
  const [text, setText] = useState('')
  const [tags, setTags] = useState<AlertTag[]>([])
  const [running, setRunning] = useState(false)
  const [stage, setStage] = useState<ExtractStage | null>(null)
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [stopped, setStopped] = useState<number | null>(null) // seconds it ran before the stop
  const controller = useRef<AbortController | null>(null)

  // Leaving the page stops the extraction too: the backend notices the closed request
  useEffect(() => () => controller.current?.abort(), [])

  // The local model runs on CPU and takes 30-70 s: show that it is working, and where
  useEffect(() => {
    if (!running) return
    const started = Date.now()
    const timer = setInterval(() => setElapsed(Math.round((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [running])

  async function extract() {
    controller.current = new AbortController()
    setRunning(true)
    setStage(null)
    setElapsed(0)
    setError(null)
    setStopped(null)
    try {
      onExtracted(await api.extractWithProgress({ text, tags: tagsText(tags) }, setStage, controller.current.signal))
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) setError(describeError(e))
    } finally {
      setRunning(false)
    }
  }

  // Aborting the request is the stop signal: the backend sees the closed connection,
  // stops the language model and drops the request if it is still waiting for the model
  function stop() {
    controller.current?.abort()
    setStopped(elapsed)
  }

  const current = STAGES.findIndex((s) => s.stage === stage)
  const usesModel = text.trim() !== ''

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
      <h3>A riasztás ATT&amp;CK tagjei (ha vannak)</h3>
      <p className="muted small">
        A detekciós szabályok (pl. Sigma, SIEM, EDR) tagjeiből a technikák modell nélkül, teljes
        megbízhatósággal kerülnek be; a taktika-tagek a felismerést segítik. A legördülő listában
        egy betű leütésével az első ilyen nevű elemre ugorhatsz.
      </p>
      <TagPicker tactics={tactics} tags={tags} onChange={setTags} />
      <div className="row">
        {running ? (
          <button type="button" className="danger" onClick={stop}>
            ■ Leállítás
          </button>
        ) : (
          <button type="button" disabled={!usesModel && tags.length === 0} onClick={extract}>
            {usesModel ? 'Technikák felismerése' : 'Tagek felvétele'}
          </button>
        )}
        {running && usesModel && (
          <span className="muted small" role="status">
            Felismerés folyamatban… {elapsed} s (lokális modell, általában 30–70 s)
          </span>
        )}
        {!running && stopped !== null && (
          <span className="muted small" role="status">
            Leállítva {stopped} s után. A modell is leállt, a következő felismerés nem vár rá.
          </span>
        )}
      </div>
      {running && usesModel && (
        <ol className="stages small" aria-label="A felismerés lépései">
          {STAGES.map((s, index) => (
            <li key={s.stage} className={index < current ? 'done' : index === current ? 'active' : ''}>
              {s.label}
            </li>
          ))}
        </ol>
      )}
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
