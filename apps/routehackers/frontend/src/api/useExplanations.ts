import { useEffect, useState } from 'react'
import type { ApiCriterion, Explanation, PersonaId } from './types'
import { api } from './client'

export type ExplanationsState = { status: 'loading' } | { status: 'error' } | { status: 'ok'; byId: Record<string, Explanation> }

/**
 * Объяснения для сохранённых отелей: GET /explain с теми же criteria и persona, что у поиска (R-57),
 * поэтому набор и порядок строк совпадают с колонками «Созвездия».
 */
export function useExplanations(hotelIds: string[], persona: PersonaId, criteria: ApiCriterion[]): ExplanationsState {
  const [state, setState] = useState<ExplanationsState>({ status: 'loading' })
  const key = hotelIds.join('|') + JSON.stringify(criteria) + persona
  useEffect(() => {
    if (hotelIds.length === 0) return
    const ctrl = new AbortController()
    setState({ status: 'loading' })
    Promise.all(hotelIds.map((id) => api.explain(id, persona, criteria, ctrl.signal).then((e) => [id, e] as const)))
      .then((pairs) => setState({ status: 'ok', byId: Object.fromEntries(pairs) }))
      .catch((e: unknown) => {
        if (!(e instanceof DOMException && e.name === 'AbortError')) setState({ status: 'error' })
      })
    return () => ctrl.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  return state
}
