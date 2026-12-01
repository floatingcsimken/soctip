import cytoscape from 'cytoscape'
import { useEffect, useMemo, useRef, useState } from 'react'

import { formatProbability, specificity, specificityTitle } from '../format'
import { LABEL_FONT_SIZE, LABEL_WIDTH, buildGraph, nextSelection } from '../graph'
import type { AnalyzeResponse, Tactic } from '../types'
import { CollapsedAttackText } from './AttackText'
import { CandidateDetails } from './CandidateDetails'
import { KnownUsers } from './KnownUsers'
import { Hint } from './Hint'

interface Props {
  analysis: AnalyzeResponse
  tactics: Tactic[]
  /** Node IDs new since the analysis shown before: drawn with a highlight ring. */
  fresh?: Set<string>
}

const NO_FRESH = new Set<string>()
const GRAPH_PADDING = 24
const MIN_HEIGHT = 220
const MAX_HEIGHT = 640

export function GraphView({ analysis, tactics, fresh = NO_FRESH }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const graph = useRef<cytoscape.Core | null>(null)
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
          size: n.size,
          fresh: fresh.has(n.id) ? 1 : 0,
        },
        position: { x: n.x, y: n.y },
      })),
      layout: { name: 'preset' },
      autoungrabify: true,
      // The selection is React state (a second click closes it), drawn with the "chosen" class
      autounselectify: true,
      boxSelectionEnabled: false,
      minZoom: 0.3,
      maxZoom: 2.5,
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            'text-wrap': 'wrap',
            'text-max-width': `${LABEL_WIDTH}px`,
            'font-size': LABEL_FONT_SIZE,
            'line-height': 1.25,
            color: color('--text'),
            'text-valign': 'bottom',
            'text-margin-y': 4,
            width: 'data(size)',
            height: 'data(size)',
          },
        },
        {
          selector: 'node[kind = "tactic"]',
          style: {
            shape: 'round-rectangle',
            width: 176,
            height: 32,
            'background-color': color('--accent-soft-solid'),
            'text-valign': 'center',
            'text-margin-y': 0,
            'font-weight': 'bold',
            'font-size': 13,
            color: color('--accent'),
          },
        },
        { selector: 'node[kind = "observed"]', style: { 'background-color': color('--node-observed') } },
        {
          selector: 'node[kind = "next"]',
          style: {
            'background-color': color('--node-next'),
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
          },
        },
        // After the kind-specific styles, so the ring also replaces the dashed border of a missed step
        {
          selector: 'node[fresh = 1]',
          style: { 'border-width': 4, 'border-style': 'solid', 'border-color': color('--fresh') },
        },
        { selector: 'node.chosen', style: { 'border-width': 3, 'border-style': 'solid', 'border-color': color('--accent') } },
      ],
    })
    cy.on('tap', 'node[kind != "tactic"]', (event) => {
      const id: string = event.target.id()
      setSelected((current) => nextSelection(current, id))
    })
    cy.on('tap', (event) => {
      if (event.target === cy) setSelected((current) => nextSelection(current, null))
    })
    // As tall as the drawing needs at the zoom that fits its width: no empty band above
    // and below a few rows, no tiny graph for many columns
    const box = cy.elements().boundingBox()
    const zoom = Math.min(1.2, (container.current.clientWidth - 2 * GRAPH_PADDING) / box.w)
    container.current.style.height = `${Math.round(Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, box.h * zoom + 2 * GRAPH_PADDING)))}px`
    cy.resize()
    cy.fit(undefined, GRAPH_PADDING)
    graph.current = cy
    return () => {
      graph.current = null
      cy.destroy()
    }
  }, [nodes, fresh])

  // Also after the graph is rebuilt, so the ring stays on the node whose details are shown
  useEffect(() => {
    const cy = graph.current
    if (!cy) return
    cy.nodes().removeClass('chosen')
    if (selected) cy.getElementById(selected).addClass('chosen')
  }, [selected, nodes, fresh])

  return (
    <section className="card">
      <h2>ATT&amp;CK matrix view</h2>
      <p className="muted small">
        Columns: ATT&amp;CK tactics in the order of the Enterprise matrix. Click a node for details; scroll to zoom.
      </p>
      <div ref={container} className="graph" role="img" aria-label="Graph of the observed and the likely steps" />
      <ul className="legend small">
        <li><span className="dot observed" /> observed</li>
        <li><span className="dot next" /> likely next step (size = probability)</li>
        <li><span className="dot missed" /> probably happened, not observed</li>
        {fresh.size > 0 && (
          <li><span className="dot fresh" /> new since the last edit</li>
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
            {candidate.phase === 'next' ? 'Likely next step' : 'Probably happened, not observed'} ·
            probability {formatProbability(candidate.probability)} ·{' '}
            {specificity(candidate.lift)} <Hint text={specificityTitle(candidate.lift)} />
          </p>
          {candidate.supporting_patterns.length > 0 && (
            <p className="small muted">
              Known users: <KnownUsers patterns={candidate.supporting_patterns} shown={6} />
            </p>
          )}
          <CandidateDetails candidate={candidate} />
        </>
      )}
      {observed && !candidate && (
        <>
          <h3>
            <span className="tid">{observed.id}</span> {observed.name} <span className="muted small">(observed)</span>
          </h3>
          <CollapsedAttackText text={observed.description} />
        </>
      )}
    </div>
  )
}
