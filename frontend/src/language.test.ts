import { describe, expect, it } from 'vitest'

// Shared with backend/tests/test_language.py: the two rules must agree on every case
import shared from '../../backend/tests/data/language_cases.json'
import { detectLanguage } from './language'

const CASES = shared.cases

describe('detectLanguage', () => {
  it('has the shared cases', () => {
    expect(CASES.length).toBeGreaterThan(5)
  })

  it.each(CASES)('$language: $text', ({ text, language }) => {
    expect(detectLanguage(text)).toBe(language)
  })
})
