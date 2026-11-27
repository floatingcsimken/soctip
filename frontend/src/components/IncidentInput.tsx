import { useEffect, useRef, useState } from 'react'

import { ApiError, api } from '../api'
import { detectLanguage } from '../language'
import { LOCAL_MODEL, loadModelChoice, saveModelChoice, usableModel } from '../models'
import { type AlertTag, tagsText } from '../tagPicker'
import type { ExtractResponse, ExtractStage, ModelOption, Tactic } from '../types'
import { ModelPicker } from './ModelPicker'
import { TagPicker } from './TagPicker'

interface Props {
  tactics: Tactic[]
  onExtracted: (result: ExtractResponse) => void
  /**
   * Asked before another model is chosen: whether the switch may happen. A switch after
   * an extraction starts a new incident, so one incident is never extracted with two models.
   */
  onModelChange?: () => boolean
  /** Whether there is text or a tag in the form (a new incident asks before clearing it). */
  onInputChange?: (hasInput: boolean) => void
}

// The backend's limit (ExtractRequest.text): longer text may be typed or pasted whole (the
// browser would cut it silently), but it cannot be sent until it is shortened
const MAX_TEXT_CHARS = 500

export function IncidentInput({ tactics, onExtracted, onModelChange, onInputChange }: Props) {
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

  useEffect(() => {
    onInputChange?.(text.trim() !== '' || tags.length > 0)
  }, [text, tags, onInputChange])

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
    if (id === model || onModelChange?.() === false) return
    // Saved first: a new incident remounts this form, which then loads the new choice
    saveModelChoice(id)
    setModel(id)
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
          { text, tags: tagsText(tags), model },
          setStage,
          controller.current.signal,
        ),
      )
      // The tags are now in the observed list, which is where they are edited or removed:
      // kept here, they would look like a mirror of that list, which they are not
      setTags([])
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
  const tooLong = text.length > MAX_TEXT_CHARS
  const language = usesModel ? detectLanguage(text) : null
  const cloud = models.find((o) => o.id === model)?.cloud ?? false
  const stages: { stage: ExtractStage; label: string }[] = [
    { stage: 'decompose', label: language === 'hu' ? 'Translating, splitting into steps' : 'Splitting into steps' },
    { stage: 'search', label: 'Searching the techniques' },
    { stage: 'select', label: 'Selecting' },
  ]
  const current = stages.findIndex((s) => s.stage === stage)

  return (
    <section className="card">
      <h2>1. Incident description</h2>
      <ModelPicker options={models} value={model} onChange={chooseModel} disabled={running} />
      <p className="muted small">
        Paste a log or an alert, or describe in your own words what you see.
      </p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={6}
        aria-invalid={tooLong}
        aria-describedby="text-length"
        placeholder="E.g.: A non-admin account queried SPN information from Active Directory…"
      />
      <p id="text-length" className={`small ${tooLong ? 'error' : 'muted'}`}>
        {text.length.toLocaleString('en-US')} / {MAX_TEXT_CHARS.toLocaleString('en-US')} characters
        {tooLong &&
          ` – ${(text.length - MAX_TEXT_CHARS).toLocaleString('en-US')} too many: shorten it to the key events to extract.`}
      </p>
      {language === 'hu' && (
        <p className="muted small">Hungarian text: the model translates it first, then splits it into steps.</p>
      )}
      {language === 'en' && <p className="muted small">English text: split into steps directly, without translation.</p>}
      <h3>ATT&amp;CK tags of the alert (if any)</h3>
      <p className="muted small">
        Techniques from the tags of detection rules (e.g. Sigma, SIEM, EDR) are added without a model,
        with full confidence; tactic tags help the extraction. In a drop-down list, typing a letter
        jumps to the first item with that name.
      </p>
      <TagPicker tactics={tactics} tags={tags} onChange={setTags} />
      <div className="row">
        {running ? (
          <button type="button" className="danger" onClick={stop}>
            ■ Stop
          </button>
        ) : (
          <button type="button" disabled={tooLong || (!usesModel && tags.length === 0)} onClick={extract}>
            {usesModel ? 'Extract techniques' : 'Add tags'}
          </button>
        )}
        {/* The ticking seconds are not in a live region: a screen reader would read them out
            every second. The current step below is announced instead. */}
        {running && usesModel && (
          <span className="muted small">
            Extracting… {elapsed} s
            {cloud ? ' (cloud model, usually 10–20 s)' : ' (local model, usually 30–70 s)'}
          </span>
        )}
        {!running && stopped !== null && (
          <span className="muted small" role="status">
            Stopped after {stopped.seconds} s.{' '}
            {stopped.cloud
              ? 'The request already sent to the cloud cannot be recalled, but no further step starts.'
              : 'The model stopped too; the next extraction does not wait for it.'}
          </span>
        )}
      </div>
      {running && usesModel && (
        <ol className="stages small" aria-label="Steps of the extraction">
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
    return `The extraction is not available now: ${error.message}. You can add techniques by hand below.`
  }
  return `The extraction failed: ${error instanceof Error ? error.message : String(error)}`
}
