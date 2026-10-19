import { createHash } from 'node:crypto'

import { describe, expect, it } from 'vitest'

import { contentSecurityPolicy } from './csp.ts'

const directive = (policy: string, name: string) =>
  policy.split('; ').find((d) => d.startsWith(`${name} `)) ?? ''

describe('contentSecurityPolicy', () => {
  it('allows only same-origin scripts and requests', () => {
    const policy = contentSecurityPolicy('<script type="module" src="/src/main.tsx"></script>')
    expect(directive(policy, 'script-src')).toBe("script-src 'self'")
    expect(directive(policy, 'connect-src')).toBe("connect-src 'self'")
    expect(policy).not.toContain('unsafe-eval')
    expect(directive(policy, 'script-src')).not.toContain('unsafe-inline')
  })

  it('allows an inline script by the hash of its exact content', () => {
    const body = 'window.$RefreshReg$ = () => {};'
    const hash = createHash('sha256').update(body).digest('base64')
    const policy = contentSecurityPolicy(`<script type="module">${body}</script><script src="/a.js"></script>`)
    expect(directive(policy, 'script-src')).toBe(`script-src 'self' 'sha256-${hash}'`)
  })
})
