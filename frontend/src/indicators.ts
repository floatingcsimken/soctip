import type { Indicator, IndicatorKind, Tactic } from './types'

/**
 * Where a concrete value of the incident is worth showing: a fixed table, not a model.
 * A step gets the values of the kinds its tactics work with (a C2 step: addresses and
 * domains; a credential step: accounts), a mitigation those it is applied to (network
 * filtering: addresses; execution prevention: files and hashes).
 */

const NETWORK: IndicatorKind[] = ['ip', 'domain', 'url']
const FILES: IndicatorKind[] = ['hash', 'file', 'path']
const ACCOUNTS: IndicatorKind[] = ['account', 'email']

const BY_TACTIC: Record<string, IndicatorKind[]> = {
  TA0001: [...NETWORK, 'email', 'file', 'hash'], // Initial Access: sender, link, attachment
  TA0002: FILES, // Execution
  TA0003: [...FILES, 'account'], // Persistence
  TA0004: ['account'], // Privilege Escalation
  TA0005: FILES, // Stealth
  TA0112: FILES, // Defense Impairment
  TA0006: ACCOUNTS, // Credential Access
  TA0007: ['host', 'ip', 'account'], // Discovery
  TA0008: ['host', 'ip', 'account'], // Lateral Movement
  TA0009: ['path', 'file', 'host'], // Collection
  TA0011: NETWORK, // Command and Control
  TA0010: NETWORK, // Exfiltration
  TA0040: ['host', 'file', 'path'], // Impact
}

const BY_MITIGATION: Record<string, IndicatorKind[]> = {
  M1037: NETWORK, // Filter Network Traffic
  M1031: NETWORK, // Network Intrusion Prevention
  M1021: ['url', 'domain'], // Restrict Web-Based Content
  M1030: ['ip', 'host'], // Network Segmentation
  M1035: ['ip', 'host'], // Limit Access to Resource Over Network
  M1038: FILES, // Execution Prevention
  M1049: ['hash', 'file'], // Antivirus/Antimalware
  M1040: FILES, // Behavior Prevention on Endpoint
  M1045: ['file'], // Code Signing
  M1026: ['account'], // Privileged Account Management
  M1018: ACCOUNTS, // User Account Management
  M1027: ['account'], // Password Policies
  M1032: ACCOUNTS, // Multi-factor Authentication
  M1036: ['account'], // Account Use Policies
  M1017: ['email', 'url', 'domain'], // User Training
}

function ofKinds(indicators: Indicator[], kinds: Iterable<IndicatorKind>): Indicator[] {
  const wanted = new Set(kinds)
  return indicators.filter((i) => wanted.has(i.kind))
}

/** The values a step works with, by its tactics. */
export function forStep(indicators: Indicator[], tacticOrders: number[], tactics: Tactic[]): Indicator[] {
  const kinds = tactics.filter((t) => tacticOrders.includes(t.order)).flatMap((t) => BY_TACTIC[t.id] ?? [])
  return ofKinds(indicators, kinds)
}

/** The values a mitigation is applied to. */
export function forMitigation(indicators: Indicator[], mitigationId: string): Indicator[] {
  return ofKinds(indicators, BY_MITIGATION[mitigationId] ?? [])
}

/** The values of several extractions of one incident, each once, in order of finding. */
export function mergeIndicators(current: Indicator[], found: Indicator[]): Indicator[] {
  const seen = new Set(current.map((i) => `${i.kind} ${i.value}`))
  return [...current, ...found.filter((i) => !seen.has(`${i.kind} ${i.value}`))]
}

export const KIND_LABELS: Record<IndicatorKind, string> = {
  url: 'URL',
  email: 'e-mail',
  ip: 'IP',
  hash: 'hash',
  path: 'path',
  account: 'account',
  file: 'file',
  domain: 'domain',
  host: 'host',
}
