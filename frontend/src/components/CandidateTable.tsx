import { Fragment, useState, type CSSProperties } from 'react'

import { formatProbability } from '../format'
import type { Candidate } from '../types'
import { CandidateDetails } from './CandidateDetails'
import { KnownUsers } from './KnownUsers'
import { Hint } from './Hint'

interface Props {
  hint: string
  candidates: Candidate[]
  /** Candidates new since the analysis shown before: highlighted and marked. */
  fresh: Set<string>
}

/** Candidates by probability; a click on one opens its reasoning below its row. */
export function CandidateTable({ hint, candidates, fresh }: Props) {
  const [open, setOpen] = useState<string | null>(null)

  return (
    <>
      <p className="muted small">{hint} Click a technique for the reasoning and the MITRE ATT&amp;CK description.</p>
      {candidates.length === 0 ? (
        <p className="muted">No candidates.</p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Technique</th>
                <th>Probability</th>
                <th>
                  Known users{' '}
                  <Hint text="Known attackers (groups, campaigns) that used this technique. Hover the names for the whole list; each name links to the report MITRE ATT&CK cites." align="end" />
                </th>
              </tr>
            </thead>
            <tbody>
              {candidates.map((c) => (
                <Fragment key={c.technique_id}>
                  <tr className={fresh.has(c.technique_id) ? 'fresh' : undefined}>
                    <td>
                      <button
                        type="button"
                        className="link"
                        aria-expanded={open === c.technique_id}
                        onClick={() => setOpen(open === c.technique_id ? null : c.technique_id)}
                      >
                        <span className="tid">{c.technique_id}</span> {c.name}
                      </button>
                      {fresh.has(c.technique_id) && <span className="badge badge-new">new</span>}
                    </td>
                    <td>
                      <div className="bar" style={{ '--value': c.probability } as CSSProperties}>
                        {formatProbability(c.probability)}
                      </div>
                    </td>
                    <td className="small">
                      <KnownUsers patterns={c.supporting_patterns} />
                    </td>
                  </tr>
                  {open === c.technique_id && (
                    <tr className="expanded">
                      <td colSpan={3}>
                        <CandidateDetails candidate={c} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
