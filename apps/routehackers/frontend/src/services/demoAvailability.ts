import type { DateWindow, WindowAvailability } from '../domain/types'

/**
 * Наличие мест по окнам дат — демо-данные: API Островка у нас нет (CLAUDE.md, R-05).
 * Детерминированно от hotel_id, чтобы один и тот же отель вёл себя одинаково при каждом поиске.
 */
const hash = (s: string) => [...s].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) >>> 0, 7)

export function demoAvailability(hotelId: string, windows: DateWindow[]): Record<string, WindowAvailability> {
  const out: Record<string, WindowAvailability> = {}
  windows.forEach((w, i) => {
    const h = hash(`${hotelId}:${i}`) % 100
    // Первое окно занято примерно у каждого пятого отеля: так виден автосдвиг дат.
    const free = i === 0 ? h >= 20 : h >= 8
    out[w.id] = { free, discountPct: free && i > 0 && h % 3 === 0 ? 10 : undefined }
  })
  return out
}
