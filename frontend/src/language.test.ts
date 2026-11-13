import { describe, expect, it } from 'vitest'

import { detectLanguage } from './language'

// The same cases as backend/tests/test_language.py: the two rules must agree
const CASES: [string, 'hu' | 'en'][] = [
  ['A támadó PowerShell-lel letöltött egy fájlt egy külső szerverről.', 'hu'],
  ['Egy nem adminisztrátori fiók SPN információkat kérdezett le az Active Directoryból.', 'hu'],
  ['A felhasznalo gepen egy script futott, majd a tamado jelszavat kert es utana kilepett.', 'hu'],
  [
    'Riasztás jött a tartományvezérlőről, utána ez a sor: EventID 4769 TicketEncryptionType 0x17 ' +
      'ServiceName svc_sql ClientAddress 10.0.4.12, majd több hasonló kérés.',
    'hu',
  ],
  ['An attacker used PowerShell to download an executable from an external server.', 'en'],
  [
    'User PELDA\\kovács.ádám logged on from 10.0.4.12; powershell.exe -nop -w hidden -enc JABz ' +
      'spawned by OUTLOOK.EXE, then 37 TGS requests with RC4 encryption for service accounts.',
    'en',
  ],
  ['4769 0x17 svc_sql 10.0.4.12', 'en'],
  ['', 'en'],
]

describe('detectLanguage', () => {
  it.each(CASES)('%s -> %s', (text, language) => {
    expect(detectLanguage(text)).toBe(language)
  })
})
