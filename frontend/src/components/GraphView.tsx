import cytoscape from 'cytoscape'
import { useEffect, useMemo, useRef, useState } from 'react'

import { formatLift, formatProbability, formatSupport } from '../format'
import { buildGraph } from '../graph'
import type { AnalyzeResponse, Tactic } from '../types'
import { AttackText, CandidateDetails } from './AttackText'

interface Props {
  analysis: AnalyzeResponse
  tactics: Tactic[]
  /** Node IDs new since the analysis shown before: drawn with a highlight ring. */
  fresh?: Set<string>
}

const NO_FRESH = new Set<string>()

export function GraphView({ analysis, tactics, fresh = NO_FRESH }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const nodes = useMemo(() => buildGraph(analysis, tactics), [analysis, tactics])

  useEffect(() => {
    if (!container.current) return
    const css = getComputedStyle(document.documentElement)
    const color = (name: string) => css.getPropertyValue(name).trim()

    const cy = cytoscape({
      container: container.current,
      elements: nodes.map((n) => ({
        data: {
          id: n.id,
          label: n.label,
          kind: n.kind,
          p: n.probability ?? 0,
          fresh: fresh.has(n.id) ? 1 : 0,
        },
        position: { x: n.x, y: n.y },
      })),
      layout: { name: 'preset' },
      autoungrabify: true,
      boxSelectionEnabled: false,
      minZoom: 0.3,
      maxZoom: 2.5,
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            'text-wrap': 'wrap',
            'text-max-width': '160px',
            'font-size': 11,
            color: color('--text'),
            'text-valign': 'bottom',
            'text-margin-y': 4,
            width: 26,
            height: 26,
          },
        },
        {
          selector: 'node[kind = "tactic"]',
          style: {
            shape: 'round-rectangle',
            width: 170,
            height: 26,
            'background-color': color('--border'),
            'text-valign': 'center',
            'text-margin-y': 0,
            'font-weight': 'bold',
            'font-size': 12,
            color: color('--muted'),
          },
        },
        { selector: 'node[kind = "observed"]', style: { 'background-color': color('--node-observed'), width: 32, height: 32 } },
        {
          selector: 'node[kind = "next"]',
          style: {
            'background-color': color('--node-next'),
            width: 'mapData(p, 0, 1, 16, 56)',
            height: 'mapData(p, 0, 1, 16, 56)',
          },
        },
        {
          selector: 'node[kind = "missed"]',
          style: {
            'background-color': color('--node-missed'),
            'background-opacity': 0.35,
            'border-width': 2,
            'border-style': 'dashed',
            'border-color': color('--node-missed'),
            width: 'mapData(p, 0, 1, 16, 44)',
            height: 'mapData(p, 0, 1, 16, 44)',
          },
        },
        // After the kind-specific styles, so the ring also replaces the dashed border of a missed step
        {
          selector: 'node[fresh = 1]',
          style: { 'border-width': 4, 'border-style': 'solid', 'border-color': color('--fresh') },
        },
        { selector: 'node:selected', style: { 'border-width': 3, 'border-color': color('--accent') } },
      ],
    })
    cy.on('tap', 'node[kind != "tactic"]', (event) => setSelected(event.target.id()))
    cy.on('tap', (event) => {
      if (event.target === cy) setSelected(null)
    })
    cy.fit(undefined, 30)
    return () => cy.destroy()
  }, [nodes, fresh])

  return (
    <section className="card">
      <h2>Támadási gráf</h2>
      <p className="muted small">
        Oszlopok: taktikák a kill chain sorrendjében. Kattints egy csomópontra a részletekért; görgetéssel nagyíthatsz.
      </p>
      <div ref={container} className="graph" role="img" aria-label="A megfigyelt és a valószínű lépések gráfja" />
      <ul className="legend small">
        <li><span className="dot observed" /> megfigyelt</li>
        <li><span className="dot next" /> valószínű következő lépés (méret = valószínűség)</li>
        <li><span className="dot missed" /> valószínűleg megtörtént, de nem látott</li>
        {fresh.size > 0 && (
          <li><span className="dot fresh" /> új a legutóbbi módosítás óta</li>
        )}
      </ul>
      {selected && <Details id={selected} analysis={analysis} />}
    </section>
  )
}

function Details({ id, analysis }: { id: string; analysis: AnalyzeResponse }) {
  const candidate = [...analysis.next_steps, ...analysis.missed_steps].find((c) => c.technique_id === id)
  const observed = analysis.observed.find((t) => t.id === id)

  return (
    <div className="details">
      {candidate && (
        <>
          <h3>
            <span className="tid">{candidate.technique_id}</span> {candidate.name}
          </h3>
          <p className="small">
            {candidate.phase === 'next' ? 'Valószínű következő lépés' : 'Valószínűleg megtörtént, de nem látott'} ·
            valószínűség {formatProbability(candidate.probability)} · lift {formatLift(candidate.lift)}
          </p>
          {candidate.supporting_patterns.length > 0 && (
            <p className="small muted">
              Alátámasztja: {formatSupport(candidate.supporting_patterns.map((p) => p.name), 6)}
            </p>
          )}
          <CandidateDetails candidate={candidate} />
        </>
      )}
      {observed && !candidate && (
        <>
          <h3>
            <span className="tid">{observed.id}</span> {observed.name} <span className="muted small">(megfigyelt)</span>
          </h3>
          <AttackText text={observed.description} />
        </>
      )}
    </div>
  )
}
