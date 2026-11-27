import { createContext, useContext } from 'react'

import type { Indicator, Tactic } from './types'

/** The concrete values of the incident, for every step and mitigation that shows them. */
export const IncidentValues = createContext<{ indicators: Indicator[]; tactics: Tactic[] }>({
  indicators: [],
  tactics: [],
})

export const useIncidentValues = () => useContext(IncidentValues)
