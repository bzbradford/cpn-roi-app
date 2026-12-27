/**
 * What the user entered, kept for the visit (the browser tab's session storage), so going to another of the CPN
 * tools and back, or reloading, doesn't clear it. Each piece of state saves under its own key and checks what it
 * reads back: the page may be newer than what was saved. Without storage (blocked in some iframes) nothing is kept.
 */
const PREFIX = 'cpn-roi:'

export function save(key: string, value: unknown): void {
  try {
    sessionStorage.setItem(PREFIX + key, JSON.stringify(value))
  } catch {
    // not kept
  }
}

/** What was saved under a key, as an object; empty when nothing usable was */
export function load(key: string): Record<string, unknown> {
  try {
    return asRecord(JSON.parse(sessionStorage.getItem(PREFIX + key) ?? 'null'))
  } catch {
    return {}
  }
}

export function asRecord(value: unknown): Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {}
}

/** One of these choices, or undefined */
export function oneOf<T extends string>(choices: readonly T[], value: unknown): T | undefined {
  return choices.find((choice) => choice === value)
}
