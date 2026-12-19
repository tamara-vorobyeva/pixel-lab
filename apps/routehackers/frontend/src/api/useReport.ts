import { useEffect, useState } from 'react'
import type { HotelReport } from './types'
import { api } from './client'

/** Один запрос /report на отель за сессию: повторное открытие окна «подробнее» берёт ответ из кэша. */
const cache = new Map<string, Promise<HotelReport>>()

function load(hotelId: string): Promise<HotelReport> {
  let p = cache.get(hotelId)
  if (!p) {
    p = api.report(hotelId).catch((e: unknown) => {
      cache.delete(hotelId)
      throw e
    })
    cache.set(hotelId, p)
  }
  return p
}

export type ReportState = { status: 'loading' } | { status: 'error' } | { status: 'ok'; report: HotelReport }

/** Отчёт «как мы это узнали» по отелю; hotelId = null — окно закрыто, запрос не идёт. */
export function useReport(hotelId: string | null): ReportState {
  const [state, setState] = useState<ReportState>({ status: 'loading' })
  useEffect(() => {
    if (!hotelId) return
    let alive = true
    setState({ status: 'loading' })
    load(hotelId)
      .then((report) => alive && setState({ status: 'ok', report }))
      .catch(() => alive && setState({ status: 'error' }))
    return () => {
      alive = false
    }
  }, [hotelId])
  return state
}
