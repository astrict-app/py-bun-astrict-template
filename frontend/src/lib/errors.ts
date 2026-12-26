import type { App } from 'vue'

type Frame = { filename: string; function: string; lineno: number }

// Enough to see what is wrong; a broken page must not send thousands.
const MAX_REPORTS = 10
const seen = new Set<string>()

/** Chrome writes "at name (file:1:2)", Firefox and Safari "name@file:1:2". */
export function framesOf(stack: string): Frame[] {
  const frames: Frame[] = []
  for (const line of stack.split('\n')) {
    const found = /^\s*at (?:(.+?) \()?(.+?):(\d+):\d+\)?$/.exec(line) ?? /^(.*?)@(.+?):(\d+):\d+$/.exec(line)
    if (!found || frames.length === 30) continue
    frames.push({
      filename: found[2].replace(/^https?:\/\/[^/]+/, '').split('?')[0].slice(0, 200),
      function: (found[1] || '?').slice(0, 200),
      lineno: Number(found[3]),
    })
  }
  return frames.reverse()
}

/** Report an error to the API, which passes it on to Astrict's Logs tab. */
export function reportError(problem: unknown) {
  const error = problem instanceof Error ? problem : new Error(String(problem))
  const key = `${error.name}:${error.message}`
  if (seen.has(key) || seen.size >= MAX_REPORTS) return
  seen.add(key)
  void fetch('/api/errors', {
    method: 'POST',
    credentials: 'same-origin',
    keepalive: true,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      name: (error.name || 'Error').slice(0, 100),
      message: error.message.slice(0, 500),
      stack: framesOf(error.stack ?? ''),
      // Without the query: it can hold search terms or tokens.
      path: location.pathname.slice(0, 200),
    }),
  }).catch(() => {})
}

/** Reports what nobody caught: in components, in events and in promises. */
export function reportErrors(app: App) {
  app.config.errorHandler = (error) => {
    console.error(error)
    reportError(error)
  }
  // Without an error there is nothing to report, as with a failed image.
  addEventListener('error', (event) => event.error && reportError(event.error))
  addEventListener('unhandledrejection', (event) => reportError(event.reason))
}
