import type { ApiCriterion, ApiImportance, Column, ExplanationLine, HotelRank, Ref } from './types'
import type { Criterion, EvidenceItem, Importance, Verdict } from '../domain/types'
import { addDays, formatRangeFull, formatRub } from '../services/dates'

/** Базовые критерии: не характеристики реестра, переключателя важности у них нет (кроме бюджета). */
export const BASE_KEYS = ['accommodation_type', 'budget', 'dates', 'guests'] as const
export const isBaseKey = (k: string) => (BASE_KEYS as readonly string[]).includes(k)
/** Важность переключается у характеристик реестра и у бюджета (R-50). */
export const hasImportanceSwitch = (k: string) => !isBaseKey(k) || k === 'budget'

const FROM_API: Record<ApiImportance, Importance> = { required: 'must', preferred: 'wish', default: 'assumed' }
const TO_API: Record<Importance, ApiImportance> = { must: 'required', wish: 'preferred', assumed: 'default' }

/**
 * Названия характеристик. Источник правды — реестр: список приходит с GET /api/characteristics
 * при старте, дополнительно запоминаются `columns[].title` из ответов поиска. Нет названия — показываем ключ.
 */
const TITLES = new Map<string, string>()

export function rememberTitles(hotels: HotelRank[]): void {
  for (const h of hotels) for (const c of h.explanation.columns) TITLES.set(c.key, c.title)
}
export function rememberRegistryTitles(items: { key: string; title: string; description?: string }[]): void {
  for (const i of items) {
    TITLES.set(i.key, i.title)
    if (i.description) DESCRIPTIONS.set(i.key, i.description)
  }
}

/**
 * Описание критерия для окна плашки. Источник правды — `description` в реестре (приходит с /api/characteristics).
 * Запасной текст (копия реестра на 28.10.2026) нужен, пока бэкенд не обновлён; ключи сверены с title реестра.
 */
const DESCRIPTIONS = new Map<string, string>()
const FALLBACK_DESCRIPTIONS: Record<string, string> = {
  quiet_night: 'Источники шума по сторонам здания: дороги по классу, ж/д и трамвай, бары/клубы, аэропорт, стадионы; оценка по фасадам', // Тишина ночью
  room_exposure: 'Какие стороны здания выходят на улицу, какие во двор, какие на открытую территорию без улицы; какие категории номеров на какой стороне', // Двор или улица
  soundproofing: 'Есть ли шумоизоляция окон, на каких этажах и в каких категориях номеров', // Шумоизоляция
  transit_frequency: 'Сколько рейсов в час у ближайших остановок (U-, S-Bahn, трамвай, автобус) днём и ночью', // Общественный транспорт
  business_nearby: 'Офисы, офисные здания и коворкинги рядом', // Офисы и коворкинги
  food_nearby: 'Кафе, рестораны, супермаркет; что открыто ночью (opening_hours)', // Еда допоздна
  green_nearby: 'Парк или сквер в пешей доступности, площадь', // Парк рядом
  kids_infra_nearby: 'Детские площадки, аптеки, больницы и поликлиники в пешей доступности', // kids-friendly
}
export const descriptionOf = (key: string): string | null => DESCRIPTIONS.get(key) ?? FALLBACK_DESCRIPTIONS[key] ?? null
export const titleOf = (key: string): string => TITLES.get(key) ?? key

const TYPE_NAMES: Record<string, string> = {
  hotel: 'Отель',
  hostel: 'Хостел',
  guest_house: 'Гостевой дом',
  motel: 'Мотель',
  apartment: 'Апартаменты',
}
export const typeName = (t: string): string => TYPE_NAMES[t] ?? t

export function guestsLabel(n: number): string {
  return n === 1 ? '1 гость' : n < 5 ? `${n} гостя` : `${n} гостей`
}

const GUEST_WORDS: Record<string, number> = { одного: 1, одну: 1, двоих: 2, двух: 2, троих: 3, трех: 3, трёх: 3, четверых: 4, четырех: 4, четырёх: 4, пятерых: 5, пяти: 5 }

/** Число гостей из фразы: «на 4 человек», «для 3 взрослых», «на троих». null — не названо. */
export function parseGuests(text: string): number | null {
  const t = text.toLowerCase()
  const digits = /(\d{1,2})\s*(?:человек|чел(?![а-яё])|гост|персон|взросл|пассажир)/.exec(t)
  if (digits) return Number(digits[1])
  const words = /(?:на|для)\s+(одного|одну|двоих|двух|троих|трех|трёх|четверых|четырех|четырёх|пятерых|пяти)(?![а-яё])/.exec(t)
  return words ? GUEST_WORDS[words[1]] : null
}

export interface DatesValue {
  from: string
  nights: number
}

export const isoDate = (d: Date): string =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

export function parseIso(iso: string): Date {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

/** Короткая подпись плашки по ключу и значению. */
export function labelFor(kind: string, value: unknown): string {
  switch (kind) {
    case 'budget':
      return typeof value === 'number' ? `до ${formatRub(value)}` : 'Бюджет'
    case 'guests':
      return typeof value === 'number' ? guestsLabel(value) : 'Гости'
    case 'dates': {
      const v = value as DatesValue | undefined
      return v?.from ? formatRangeFull(parseIso(v.from), v.nights) : 'Даты'
    }
    case 'accommodation_type': {
      const list = Array.isArray(value) ? value : []
      const names = list.map((x) =>
        typeof x === 'string' ? typeName(x) : `Не ${((x as { exclude?: string[] }).exclude ?? []).map(typeName).join(', ').toLowerCase()}`,
      )
      return names.join(', ') || 'Тип размещения'
    }
    default:
      return titleOf(kind)
  }
}

export function fromApi(c: ApiCriterion): Criterion {
  const importance = FROM_API[c.importance]
  return {
    id: c.key,
    kind: c.key,
    label: labelFor(c.key, c.value),
    importance,
    value: c.value,
    heard: importance === 'assumed' ? undefined : c.source_text,
    hint: importance === 'assumed' ? 'по умолчанию для выбранной персоны' : undefined,
  }
}

export function toApi(c: Criterion): ApiCriterion {
  return { key: c.kind, value: c.value ?? true, importance: TO_API[c.importance], source_text: c.heard ?? c.hint ?? '' }
}

/** Диапазон дат для окон наличия: начало и число ночей из критерия «даты». */
export function datesOf(criteria: Criterion[]): { from: number; nights: number } {
  const d = criteria.find((c) => c.kind === 'dates')?.value as DatesValue | undefined
  if (d?.from) return { from: parseIso(d.from).getTime(), nights: d.nights }
  return { from: addDays(new Date(), 1).getTime(), nights: 1 }
}

/** Вердикт строки: «подходит» / «компромисс» / «не подтверждено» — по спискам, которые построил сервер. */
export function evidenceItems(h: HotelRank): EvidenceItem[] {
  return evidenceFromExplanation(h.explanation)
}

export function evidenceFromExplanation(ex: HotelRank['explanation']): EvidenceItem[] {
  const find = (list: ExplanationLine[], key: string) => list.find((l) => l.key === key) ?? null
  return ex.columns.map((column) => {
    const bad = find(ex.not_matching, column.key)
    const trade = find(ex.tradeoffs, column.key)
    const good = find(ex.matches, column.key)
    let verdict: Verdict = 'none'
    let line: ExplanationLine | null = good
    if (bad || column.status === 'unknown') {
      verdict = 'unconfirmed'
      line = bad ?? good
    } else if (trade) {
      verdict = 'tradeoff'
      line = trade
    } else if (good) verdict = 'match'
    return { column, verdict, line }
  })
}

/** Заголовок подборки: сколько показано сразу и сколько всего нашлось. */
export const deckTitle = (found: number): string =>
  found >= 5 ? `Топ-5 отелей по Вашему запросу (всего ${found})` : `Отели по Вашему запросу (всего ${found})`

/** Ключи характеристик, которые назвал пользователь; null — не назвал ни одной (показываем всё, что вернул сервер). */
export function namedKeys(criteria: Criterion[]): Set<string> | null {
  const keys = criteria.filter((c) => !isBaseKey(c.kind)).map((c) => c.kind)
  return keys.length > 0 ? new Set(keys) : null
}

/** Цена в сутки: середина диапазона демо-цен (R-44, R-49), округлённая до сотен. */
export function midPrice(h: HotelRank): number | null {
  if (!h.price_known || h.price_from == null || h.price_to == null) return null
  return Math.round((h.price_from + h.price_to) / 2 / 100) * 100
}

const METHOD_NAMES: Record<string, string> = {
  open_data: 'открытые данные',
  computed_geo: 'расчёт по геоданным',
  hotelier: 'ответ отельера (имитация)',
  text_extracted: 'извлечено из текста',
}
export const methodName = (m?: string): string => (m ? (METHOD_NAMES[m] ?? m) : '')

export function ruDate(iso?: string): string {
  if (!iso) return ''
  const [y, m, d] = iso.split('-')
  return d && m ? `${d}.${m}.${y}` : iso
}

/** Значения из API приходят с английскими единицами (`89.9 m`, `26.8 trips/h`, `14 places`): переводим для показа. */
export function valueText(raw: string): string {
  const m = raw.trim().match(/^(-?\d+(?:\.\d+)?)\s*(.*)$/)
  if (!m) return raw
  const num = Number(m[1])
  const unit = m[2]
  const fmt = (n: number, digits = 0) => n.toLocaleString('ru-RU', { maximumFractionDigits: digits })
  if (unit === 'm') return `${fmt(num)} м`
  if (unit === 'trips/h') return `${fmt(num)} рейсов в час`
  if (unit === 'places') return `${fmt(num)} мест`
  if (unit === 'categories') return `${fmt(num)} из 3 категорий`
  if (unit === '' && num >= 0 && num <= 1) return `оценка ${fmt(num, 2)} из 1`
  return raw
}

/** Тишина словами: оценку 0–1 в дБ не переводим (числа дБ API не отдаёт), подпись называет уровень и тип источника. */
export function quietLabel(column: Column): string | null {
  if (!column.key.startsWith('quiet') || !/^[0-9.]+$/.test(column.value_text.trim())) return null
  const v = Number(column.value_text)
  const level = v >= 0.7 ? 'тихо' : v >= 0.4 ? 'умеренный шум' : 'шумно'
  const src = column.ref[0]?.method === 'open_data' ? 'по шумовой карте Берлина' : 'по оценке OSM'
  return `${level}, ${src}`
}

export const refOf = (column: Column): Ref | null => column.ref[0] ?? null
