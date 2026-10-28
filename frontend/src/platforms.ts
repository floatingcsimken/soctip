// ATT&CK platform names as of v20.0; a name not listed here goes to the "other" group,
// so a new release cannot hide a platform.

export interface PlatformGroup {
  label: string
  platforms: string[]
}

/** PRE: the attacker's own preparation (reconnaissance, resources), on no system of ours. */
export const PREPARATION = 'PRE'

const GROUPS: PlatformGroup[] = [
  { label: 'Végpontok és szerverek', platforms: ['Windows', 'Linux', 'macOS'] },
  { label: 'Virtualizáció és konténerek', platforms: ['ESXi', 'Containers'] },
  { label: 'Felhő és identitás', platforms: ['IaaS', 'SaaS', 'Office Suite', 'Identity Provider'] },
  { label: 'Hálózat', platforms: ['Network Devices'] },
  { label: 'A támadó előkészületei', platforms: [PREPARATION] },
]

/** Typical environments; every preset keeps PRE, which happens whatever the environment. */
export const PRESETS: PlatformGroup[] = [
  { label: 'Windows-tartomány (AD)', platforms: ['Windows', PREPARATION] },
  { label: 'Linux-szerverek', platforms: ['Linux', 'Containers', PREPARATION] },
  { label: 'Microsoft 365 / felhős iroda', platforms: ['Office Suite', 'SaaS', 'Identity Provider', PREPARATION] },
  { label: 'Felhő-infrastruktúra', platforms: ['IaaS', 'Containers', 'Identity Provider', PREPARATION] },
  {
    label: 'Hibrid vállalati hálózat',
    platforms: ['Windows', 'Linux', 'macOS', 'Office Suite', 'Identity Provider', 'Network Devices', PREPARATION],
  },
]

/** The groups with the platforms the backend knows; unlisted ones under "Egyéb". */
export function groupPlatforms(available: string[]): PlatformGroup[] {
  const known = new Set(GROUPS.flatMap((g) => g.platforms))
  const groups = GROUPS.map((g) => ({ ...g, platforms: g.platforms.filter((p) => available.includes(p)) }))
  const other = available.filter((p) => !known.has(p))
  if (other.length) groups.push({ label: 'Egyéb', platforms: other })
  return groups.filter((g) => g.platforms.length > 0)
}

/** A preset's platforms that exist in the loaded release. */
export function presetPlatforms(preset: PlatformGroup, available: string[]): string[] {
  return preset.platforms.filter((p) => available.includes(p))
}

/** Switch a whole group on, or off if it is fully on already. */
export function toggleGroup(selected: string[], group: string[]): string[] {
  const allOn = group.every((p) => selected.includes(p))
  return allOn ? selected.filter((p) => !group.includes(p)) : [...selected, ...group.filter((p) => !selected.includes(p))]
}

export const sameSet = (a: string[], b: string[]) => a.length === b.length && a.every((p) => b.includes(p))
