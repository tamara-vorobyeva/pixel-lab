import { useEffect, useState } from 'react'
import type { HotelQuestion } from './types'
import { api } from './client'

/** Один запрос /questions на отель за сессию: строки карточки и окно «подробнее» берут ответ из кэша. */
const cache = new Map<string, Promise<HotelQuestion[]>>()

function load(hotelId: string): Promise<HotelQuestion[]> {
  let p = cache.get(hotelId)
  if (!p) {
    p = api.questions(hotelId).catch((e: unknown) => {
      cache.delete(hotelId)
      throw e
    })
    cache.set(hotelId, p)
  }
  return p
}

/** Вопросы агента к (имитированному) отельеру по отелю; null — ещё загружаются или не загрузились. */
export function useQuestions(hotelId: string): HotelQuestion[] | null {
  const [list, setList] = useState<HotelQuestion[] | null>(null)
  useEffect(() => {
    let alive = true
    setList(null)
    load(hotelId)
      .then((l) => alive && setList(l))
      .catch(() => undefined)
    return () => {
      alive = false
    }
  }, [hotelId])
  return list
}
