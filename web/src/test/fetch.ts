/** A fake fetch for tests: answers each request with the handler's [status, body], and records the requests */
export function fakeFetch(
  handler: (url: string, body: unknown) => [number, unknown] | Promise<[number, unknown]>,
) {
  const calls: { url: string; body: unknown }[] = []
  const fn = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const request = input instanceof Request ? input : new Request(String(input), init)
    const text = request.method === 'GET' ? '' : await request.text()
    const body = text ? JSON.parse(text) : undefined
    calls.push({ url: request.url, body })
    if (request.signal.aborted) throw new DOMException('aborted', 'AbortError')
    const [status, payload] = await handler(request.url, body)
    return new Response(JSON.stringify(payload), { status, headers: { 'Content-Type': 'application/json' } })
  }
  return Object.assign(fn as typeof fetch, { calls })
}
