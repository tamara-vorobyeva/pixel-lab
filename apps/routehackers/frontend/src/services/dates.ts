import type { DateWindow } from '../domain/types'

const MONTHS = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек']

export function addDays(d: Date, n: number): Date {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate())
  x.setDate(x.getDate() + n)
  return x
}

/** Понедельник–пятница следующей недели (4 ночи). */
export function nextWeekRange(now: Date): { from: Date; nights: number } {
  const day = now.getDay()
  const toMon = (8 - day) % 7 || 7
  return { from: addDays(now, toMon), nights: 4 }
}

/** Ближайшие выходные: суббота–воскресенье (1 ночь). */
export function weekendRange(now: Date): { from: Date; nights: number } {
  const toSat = (6 - now.getDay() + 7) % 7
  return { from: addDays(now, toSat), nights: 1 }
}

const MONTHS_FULL = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']

/** Диапазон с полными названиями месяцев: «2–6 ноября», «31 октября – 1 ноября». */
export function formatRangeFull(from: Date, nights: number): string {
  const to = addDays(from, nights)
  if (nights === 0) return `${from.getDate()} ${MONTHS_FULL[from.getMonth()]}`
  if (from.getMonth() === to.getMonth()) return `${from.getDate()}–${to.getDate()} ${MONTHS_FULL[to.getMonth()]}`
  return `${from.getDate()} ${MONTHS_FULL[from.getMonth()]} – ${to.getDate()} ${MONTHS_FULL[to.getMonth()]}`
}

export function formatRange(from: Date, nights: number): string {
  const to = addDays(from, nights)
  if (nights === 0) return `${from.getDate()} ${MONTHS[from.getMonth()]}`
  if (from.getMonth() === to.getMonth()) {
    return `${from.getDate()}–${to.getDate()} ${MONTHS[to.getMonth()]}`
  }
  return `${from.getDate()} ${MONTHS[from.getMonth()]} – ${to.getDate()} ${MONTHS[to.getMonth()]}`
}

/** Три окна: выбранное и две следующие недели. */
export function buildWindows(fromMs: number, nights: number): DateWindow[] {
  const from = new Date(fromMs)
  return [0, 1, 2].map((i) => ({
    id: `w${i}`,
    label: formatRangeFull(addDays(from, i * 7), nights),
  }))
}

export function formatRub(n: number): string {
  return `${Math.round(n).toLocaleString('ru-RU')} ₽`
}
