// Доменные типы «СО!звездие». Форма данных поиска — по контракту API (src/api/types.ts).
import type { ApiStatus, Column, Coverage, ExplanationLine, HotelRank } from '../api/types'

export type Persona = 'business' | 'family' | 'solo'

/** must = required, wish = preferred, assumed = default (тихое умолчание, видно приглушённо). */
export type Importance = 'must' | 'wish' | 'assumed'

/** Ключ из реестра характеристик или базовый: accommodation_type | budget | dates | guests. */
export type CriterionKind = string

export interface Criterion {
  /** Совпадает с ключом: один критерий на ключ (сервер заменяет критерий с тем же key). */
  id: string
  kind: CriterionKind
  label: string
  importance: Importance
  /** Значение как в API: budget — ₽, dates — {from, nights}, guests — число, прочее — true или список. */
  value?: unknown
  /** Пояснение для умолчаний. */
  hint?: string
  /** Фрагмент речи, из которого получена плашка. */
  heard?: string
}

/** ● confirmed — факт; ◐ inferred — вывод; ○ unknown — данных нет; ⚠ conflict — источники расходятся. */
export type EvidenceLevel = ApiStatus

export type Verdict = 'match' | 'tradeoff' | 'unconfirmed' | 'none'

/** Строка разбора на карточке: колонка ответа + вердикт, выведенный из matches/tradeoffs/not_matching. */
export interface EvidenceItem {
  column: Column
  verdict: Verdict
  /** Готовая строка сервера (для конфликта содержит оба значения). */
  line: ExplanationLine | null
}

export type RankedHotel = HotelRank

export interface DateWindow {
  id: string
  label: string
}

export interface WindowAvailability {
  free: boolean
  discountPct?: number
}

export interface Relaxation {
  key: string
  label: string
  found: number
  action: 'make_preferred' | 'remove'
  few: boolean
}

export type { Coverage }

export type Phase =
  | 'idle'
  | 'listening'
  | 'clarifying'
  | 'searching'
  | 'results'
  | 'empty'
  | 'error'
  | 'checkout'

/** Фаза визуальной анимации. Не зависит от того, как получены результаты. */
export type AnimPhase = 'idle' | 'gather' | 'spin' | 'settle' | 'dock'

export type ErrorKind = 'speech_denied' | 'speech_empty' | 'speech_unsupported' | 'speech_network' | 'speech_no_mic' | 'search_failed'

export interface ClarifyOption {
  label: string
  value: number | string
}

export interface Clarification {
  id: 'budget' | 'purpose' | 'family'
  question: string
  options: ClarifyOption[]
  defaultValue: number | string
  /** Подпись умолчания, которое применится без ответа. */
  defaultLabel: string
  answered?: number | string
}

export interface SearchProgress {
  progress: number
  status: string
}
