import { formatProbability } from './format'
import type { ApplyStep, MitigationScore } from './types'

/**
 * "How to apply" a mitigation as a YAML card, one document per likely step. The
 * layout recalls a Sigma rule, but the keys are our own on purpose: it is guidance
 * to read, not a rule a Sigma converter could run. Only ATT&CK data and the
 * ranking go in; a field without data is left out.
 */

const WIDTH = 76

/** A scalar as YAML: plain when that is unambiguous, otherwise double-quoted. */
export function yamlScalar(value: string, inFlow = false): string {
  const risky =
    value === '' ||
    value !== value.trim() ||
    /^[-?:,[\]{}#&*!|>'"%@`]/.test(value) ||
    /: | #|:$/.test(value) ||
    (inFlow && /[,[\]{}]/.test(value))
  return risky ? JSON.stringify(value) : value
}

/** A folded block (">-"): words wrapped at WIDTH, paragraphs kept apart by blank lines. */
function folded(text: string, indent = '  '): string[] {
  const lines: string[] = []
  text.split(/\n\s*\n/).forEach((paragraph, index) => {
    if (index > 0) lines.push('')
    let line = ''
    for (const word of paragraph.split(/\s+/).filter(Boolean)) {
      if (line && indent.length + line.length + 1 + word.length > WIDTH) {
        lines.push(indent + line)
        line = word
      } else {
        line = line ? `${line} ${word}` : word
      }
    }
    if (line) lines.push(indent + line)
  })
  return lines
}

function stepDocument(mitigation: MitigationScore, step: ApplyStep): string {
  const lines = [
    `mitigation: ${yamlScalar(`${mitigation.id} ${mitigation.name}`)}`,
    `technique: ${yamlScalar(`${step.technique_id} ${step.name}`)}`,
    `probability: ${formatProbability(step.probability)}`,
    `phase: ${step.phase}`,
  ]
  if (step.platforms.length > 0)
    lines.push(`platforms: [${step.platforms.map((p) => yamlScalar(p, true)).join(', ')}]`)
  if (step.guidance.trim()) lines.push('guidance: >-', ...folded(step.guidance))
  if (step.references.length > 0) lines.push('references:', ...step.references.map((r) => `  - ${yamlScalar(r)}`))
  return lines.join('\n')
}

/** The whole card: the steps' documents separated by "---", most probable first. */
export function applyCard(mitigation: MitigationScore): string {
  return mitigation.apply.map((step) => stepDocument(mitigation, step)).join('\n---\n')
}
