import type { ApiCriterion, Explanation, HotelQuestion, HotelReport, PersonaId, SearchRequest, SearchResponse } from './types'

/** Таймаут с запасом на холодный старт машины на Fly.io. */
const TIMEOUT_MS = 30000

async function request<T>(path: string, init: RequestInit | undefined, signal?: AbortSignal): Promise<T> {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS)
  const onAbort = () => ctrl.abort()
  signal?.addEventListener('abort', onAbort, { once: true })
  try {
    const res = await fetch(path, { ...init, signal: ctrl.signal })
    if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`)
    return (await res.json()) as T
  } catch (e) {
    // Отмена вызывающим кодом — штатная ситуация, таймаут — ошибка.
    if (signal?.aborted) throw new DOMException('Aborted', 'AbortError')
    throw e
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', onAbort)
  }
}

export const api = {
  search(body: SearchRequest, signal?: AbortSignal): Promise<SearchResponse> {
    return request<SearchResponse>(
      '/api/search',
      { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) },
      signal,
    )
  },
  explain(hotelId: string, persona: PersonaId, criteria: ApiCriterion[], signal?: AbortSignal): Promise<Explanation> {
    const q = new URLSearchParams({ persona, criteria: JSON.stringify(criteria) })
    return request<Explanation>(`/api/hotels/${encodeURIComponent(hotelId)}/explain?${q}`, undefined, signal)
  },
  questions(hotelId: string, signal?: AbortSignal): Promise<HotelQuestion[]> {
    return request<HotelQuestion[]>(`/api/hotels/${encodeURIComponent(hotelId)}/questions`, undefined, signal)
  },
  report(hotelId: string, signal?: AbortSignal): Promise<HotelReport> {
    return request<HotelReport>(`/api/hotels/${encodeURIComponent(hotelId)}/report`, undefined, signal)
  },
  characteristics(signal?: AbortSignal): Promise<{ key: string; title: string; description?: string }[]> {
    return request<{ key: string; title: string; description?: string }[]>('/api/characteristics', undefined, signal)
  },
}
