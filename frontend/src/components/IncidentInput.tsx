import { type ReactNode, useEffect, useRef, useState } from 'react'

import { ApiError, api } from '../api'
import { detectLanguage } from '../language'
import { LOCAL_MODEL, loadModelChoice, saveModelChoice, usableModel } from '../models'
import { type AlertTag, tagsText } from '../tagPicker'
import type { ExtractResponse, ExtractStage, ModelOption, Tactic } from '../types'
import { ModelPicker } from './ModelPicker'
import { TagPicker } from './TagPicker'

interface Props {
  tactics: Tactic[]
  /** The selected environment items, sent with the extraction. */
  environment: string[]
  onExtracted: (result: ExtractResponse) => void
  /** Shown just before the button: the optional environment picker, locked while running. */
  children?: (running: boolean) => ReactNode
}

// The backend's limit (ExtractRequest.text): longer text is rejected, so it is not accepted here
const MAX_TEXT_CHARS = 20_000

export function IncidentInput({ tactics, environment, onExtracted, children }: Props) {
  const [text, setText] = useState('')
  const [tags, setTags] = useState<AlertTag[]>([])
  const [models, setModels] = useState<ModelOption[]>([])
  const [model, setModel] = useState(LOCAL_MODEL)
  const [running, setRunning] = useState(false)
  const [stage, setStage] = useState<ExtractStage | null>(null)
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState<string | null>(null)
  // How long it ran before the stop, and on which kind of model (the choice may change after)
  const [stopped, setStopped] = useState<{ seconds: number; cloud: boolean } | null>(null)
  const controller = useRef<AbortController | null>(null)

  // The remembered choice, if it can still be used (a key may have been removed since)
  useEffect(() => {
    api
      .models()
      .then((options) => {
        setModels(options)
        setModel(usableModel(options, loadModelChoice()))
      })
      .catch(() => setModels([]))
  }, [])

  // Leaving the page stops the extraction too: the backend notices the closed request
  useEffect(() => () => controller.current?.abort(), [])

  // A model call takes 10-70 s: show that it is working, and where
  useEffect(() => {
    if (!running) return
    const started = Date.now()
    const timer = setInterval(() => setElapsed(Math.round((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [running])

  function chooseModel(id: string) {
    setModel(id)
    saveModelChoice(id)
  }

  async function extract() {
    controller.current = new AbortController()
    setRunning(true)
    setStage(null)
    setElapsed(0)
    setError(null)
    setStopped(null)
    try {
      onExtracted(
        await api.extractWithProgress(
          { text, tags: tagsText(tags), model, environment },
          setStage,
          controller.current.signal,
        ),
      )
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
    setStopped({ seconds: elapsed, cloud })
  }

  const usesModel = text.trim() !== ''
  const language = usesModel ? detectLanguage(text) : null
  const cloud = models.find((o) => o.id === model)?.cloud ?? false
  const stages: { stage: ExtractStage; label: string }[] = [
    { stage: 'decompose', label: language === 'hu' ? 'Fordítás, lépésekre bontás' : 'Lépésekre bontás' },
    { stage: 'search', label: 'Keresés a technikák között' },
    { stage: 'select', label: 'Kiválasztás' },
  ]
  const current = stages.findIndex((s) => s.stage === stage)

  return (
    <section className="card">
      <h2>1. Incidens leírása</h2>
      <ModelPicker options={models} value={model} onChange={chooseModel} disabled={running} />
      <p className="muted small">
        Másolj be egy logot vagy riasztást, vagy írd le a saját szavaiddal, mit látsz.
      </p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={6}
        maxLength={MAX_TEXT_CHARS}
        aria-describedby="text-length"
        placeholder="E.g.: A non-admin account queried SPN information from Active Directory…"
      />
      <p id="text-length" className={`small ${text.length >= MAX_TEXT_CHARS ? 'warning' : 'muted'}`}>
        {text.length.toLocaleString('hu-HU')} / {MAX_TEXT_CHARS.toLocaleString('hu-HU')} karakter
        {text.length >= MAX_TEXT_CHARS && ' – a szöveg ennél nem lehet hosszabb.'}
      </p>
      {language === 'hu' && !cloud && (
        <p className="warning small">
          Magyar szövegnek tűnik: a lokális modell előbb lefordítja, ez lassabb és kevésbé pontos.
          Gyorsabb, ha angolul írod, vagy válassz felhős modellt. Így is elküldheted.
        </p>
      )}
      {language === 'hu' && cloud && (
        <p className="muted small">Magyar szöveg: a modell előbb lefordítja, aztán lépésekre bontja.</p>
      )}
      {language === 'en' && <p className="muted small">Angol szöveg: fordítás nélkül, közvetlenül lépésekre bontja.</p>}
      <h3>A riasztás ATT&amp;CK tagjei (ha vannak)</h3>
      <p className="muted small">
        A detekciós szabályok (pl. Sigma, SIEM, EDR) tagjeiből a technikák modell nélkül, teljes
        megbízhatósággal kerülnek be; a taktika-tagek a felismerést segítik. A legördülő listában
        egy betű leütésével az első ilyen nevű elemre ugorhatsz.
      </p>
      <TagPicker tactics={tactics} tags={tags} onChange={setTags} />
      {children?.(running)}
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
        {/* The ticking seconds are not in a live region: a screen reader would read them out
            every second. The current step below is announced instead. */}
        {running && usesModel && (
          <span className="muted small">
            Felismerés folyamatban… {elapsed} s
            {cloud ? ' (felhős modell, általában 10–20 s)' : ' (lokális modell, általában 30–70 s)'}
          </span>
        )}
        {!running && stopped !== null && (
          <span className="muted small" role="status">
            Leállítva {stopped.seconds} s után.{' '}
            {stopped.cloud
              ? 'A már elküldött felhős kérés nem vonható vissza, de újabb lépés nem indul.'
              : 'A modell is leállt, a következő felismerés nem vár rá.'}
          </span>
        )}
      </div>
      {running && usesModel && (
        <ol className="stages small" aria-label="A felismerés lépései">
          {stages.map((s, index) => (
            <li key={s.stage} className={index < current ? 'done' : index === current ? 'active' : ''}>
              {s.label}
            </li>
          ))}
        </ol>
      )}
      {running && usesModel && current >= 0 && (
        <p className="visually-hidden" role="status">
          {stages[current].label}
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  )
}

function describeError(error: unknown): string {
  if (error instanceof ApiError && error.status === 503) {
    return `A felismerés most nem elérhető: ${error.message}. A technikákat lent kézzel is felveheted.`
  }
  return `A felismerés nem sikerült: ${error instanceof Error ? error.message : String(error)}`
}
