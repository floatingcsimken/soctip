import { useEffect, useId, useState } from 'react'

import { api } from '../api'
import {
  type AlertTag,
  addTag,
  optionLabel,
  parentTechniques,
  removeTag,
  subTechniques,
  tacticTag,
  techniqueTag,
} from '../tagPicker'
import type { Tactic, Technique } from '../types'

interface Props {
  tactics: Tactic[]
  tags: AlertTag[]
  onChange: (tags: AlertTag[]) => void
}

/** The alert's ATT&CK tags, chosen from the release: technique, then sub-technique. */
export function TagPicker({ tactics, tags, onChange }: Props) {
  const [catalog, setCatalog] = useState<Technique[]>([])
  const [failed, setFailed] = useState(false)
  const [tactic, setTactic] = useState('')
  const [technique, setTechnique] = useState('')
  const [sub, setSub] = useState('')
  const tacticId = useId()

  useEffect(() => {
    api
      .techniqueCatalog()
      .then(setCatalog)
      .catch(() => setFailed(true))
  }, [])

  const selectedTactic = tactics.find((t) => t.id === tactic) ?? null
  const parents = parentTechniques(catalog, selectedTactic?.order ?? null)
  const subs = technique ? subTechniques(catalog, technique) : []
  const byId = new Map(catalog.map((t) => [t.id, t]))

  function chooseTactic(id: string) {
    setTactic(id)
    const order = tactics.find((t) => t.id === id)?.order ?? null
    // A technique of another tactic would stay selected but no longer be listed
    if (technique && !parentTechniques(catalog, order).some((t) => t.id === technique)) {
      setTechnique('')
      setSub('')
    }
  }

  function chooseTechnique(id: string) {
    setTechnique(id)
    setSub('')
  }

  function add() {
    const chosen = byId.get(sub || technique)
    if (!chosen) return
    onChange(addTag(tags, techniqueTag(chosen)))
    setTechnique('')
    setSub('')
  }

  if (failed) {
    return <p className="error small">A technikák listája nem tölthető be.</p>
  }

  return (
    <div className="tag-picker">
      <div className="field small">
        <label htmlFor={tacticId}>Taktika (szűrő)</label>
        <div className="row tight">
          <select id={tacticId} value={tactic} onChange={(e) => chooseTactic(e.target.value)}>
            <option value="">Minden taktika</option>
            {[...tactics]
              .sort((a, b) => a.order - b.order)
              .map((t) => (
                <option key={t.id} value={t.id}>
                  {optionLabel(t)}
                </option>
              ))}
          </select>
          <button
            type="button"
            className="secondary"
            disabled={!selectedTactic}
            onClick={() => selectedTactic && onChange(addTag(tags, tacticTag(selectedTactic)))}
          >
            Taktika felvétele
          </button>
        </div>
      </div>
      <label className="field small">
        Technika
        <select value={technique} onChange={(e) => chooseTechnique(e.target.value)} disabled={catalog.length === 0}>
          <option value="">{catalog.length === 0 ? 'Betöltés…' : `– válassz (${parents.length}) –`}</option>
          {parents.map((t) => (
            <option key={t.id} value={t.id}>
              {optionLabel(t)}
            </option>
          ))}
        </select>
      </label>
      <label className="field small">
        Altechnika
        <select value={sub} onChange={(e) => setSub(e.target.value)} disabled={subs.length === 0}>
          <option value="">{technique && subs.length === 0 ? 'Nincs altechnikája' : '(nincs – a fő technika)'}</option>
          {subs.map((t) => (
            <option key={t.id} value={t.id}>
              {optionLabel(t)}
            </option>
          ))}
        </select>
      </label>
      <div className="row">
        <button type="button" className="secondary" disabled={!technique} onClick={add}>
          + Hozzáadás
        </button>
      </div>
      {tags.length > 0 && (
        <ul className="chips selected-tags" aria-label="Kiválasztott tagek">
          {tags.map((t) => (
            <li key={t.id} className="chip chip-on">
              <span className="tid">{t.id}</span> {t.label}
              <button
                type="button"
                className="icon"
                aria-label={`${t.label} eltávolítása`}
                onClick={() => onChange(removeTag(tags, t.id))}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
