import { useEffect, useState } from 'react'

import { api } from '../api'
import type { Technique } from '../types'

interface Props {
  onSelect: (technique: Technique) => void
}

const DEBOUNCE_MS = 250
const MIN_QUERY_LENGTH = 2

export function TechniqueSearch({ onSelect }: Props) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<Technique[]>([])

  const searchable = query.trim().length >= MIN_QUERY_LENGTH

  useEffect(() => {
    if (!searchable) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      api
        .searchTechniques(query.trim(), controller.signal)
        .then(setResults)
        .catch(() => setResults([]))
    }, DEBOUNCE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [query, searchable])
  const visible = searchable ? results : []

  function select(technique: Technique) {
    onSelect(technique)
    setQuery('')
    setResults([])
  }

  return (
    <div className="search">
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Add a technique by hand (ID or name, e.g. T1021 or kerberos)"
        aria-label="Search techniques"
      />
      {visible.length > 0 && (
        <ul className="search-results" aria-label="Results">
          {visible.map((t) => (
            <li key={t.id}>
              <button type="button" onClick={() => select(t)}>
                <span className="tid">{t.id}</span> {t.name}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
