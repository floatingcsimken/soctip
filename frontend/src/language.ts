// The backend's rule (backend/app/extraction/language.py), for the warning while typing.
// The backend decides the path itself; the shared test cases keep the two in line.

export type Language = 'hu' | 'en'

const HUNGARIAN_LETTERS = new Set('áéíóöőúüű')
// Frequent Hungarian words that are no English words ("a", "is", "van" are both)
const HUNGARIAN_WORDS = new Set([
  'és', 'es', 'hogy', 'egy', 'az', 'nem', 'volt', 'lett', 'után', 'utan', 'majd',
  'vagy', 'meg', 'amely', 'amelyet', 'ami', 'amit', 'ezután', 'ezutan', 'során',
  'soran', 'keresztül', 'segítségével', 'miatt', 'alatt', 'szerint', 'pedig',
  'csak', 'már', 'még', 'több', 'egyik', 'gépen', 'gepen', 'gépről', 'géppel',
  'felhasználó', 'felhasznalo', 'fiók', 'fiokkal', 'fájlt', 'fajlt', 'parancsot',
  'támadó', 'tamado', 'szerverre', 'szerverről', 'hálózaton', 'jelszó', 'jelszavat',
])
const WORD = /[\p{L}]+/gu

const ACCENTED_SHARE = 0.15
const WORD_HITS = 2
const WORD_SHARE = 0.03

export function detectLanguage(text: string): Language {
  // "á" may arrive as "a" plus a combining accent (NFD, e.g. copied on macOS): compose it
  const words = text.normalize('NFC').toLowerCase().match(WORD) ?? []
  if (words.length === 0) return 'en'
  const accented = words.filter((w) => [...w].some((c) => HUNGARIAN_LETTERS.has(c))).length
  const hits = words.filter((w) => HUNGARIAN_WORDS.has(w)).length
  if (accented / words.length >= ACCENTED_SHARE) return 'hu'
  if (hits >= WORD_HITS && hits / words.length >= WORD_SHARE) return 'hu'
  return 'en'
}
