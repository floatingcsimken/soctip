import { createHash } from 'node:crypto'

import type { Plugin } from 'vite'

/**
 * Content-Security-Policy for the page: scripts, styles and requests only from the page's
 * own origin. Even if foreign code got into the page, it could not load further code or
 * send the typed incident text anywhere (connect-src, img-src, form-action).
 *
 * Inline scripts are allowed one by one, by the SHA-256 hash of their content, not with
 * 'unsafe-inline': in development React Fast Refresh adds one, the production build has none.
 * Styles keep 'unsafe-inline': React style attributes and Cytoscape set element styles,
 * and a style cannot send data out under this policy.
 */
const INLINE_SCRIPT = /<script\b(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g

export function contentSecurityPolicy(html: string): string {
  const hashes = [...html.matchAll(INLINE_SCRIPT)].map(
    ([, body]) => `'sha256-${createHash('sha256').update(body).digest('base64')}'`,
  )
  return [
    "default-src 'self'",
    ["script-src 'self'", ...hashes].join(' '),
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "connect-src 'self'", // fetch to the API and the dev server's HMR websocket only
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'none'",
  ].join('; ')
}

/** Adds the policy as a <meta> tag after every other plugin has changed the HTML. */
export function cspPlugin(): Plugin {
  return {
    name: 'content-security-policy',
    transformIndexHtml: {
      order: 'post',
      handler: (html) => ({
        html,
        tags: [
          {
            tag: 'meta',
            attrs: { 'http-equiv': 'Content-Security-Policy', content: contentSecurityPolicy(html) },
            injectTo: 'head-prepend', // applies only to what comes after it
          },
        ],
      }),
    },
  }
}

// A <meta> policy cannot forbid framing; this header does (clickjacking)
export const FRAME_HEADERS = { 'Content-Security-Policy': "frame-ancestors 'none'" }
