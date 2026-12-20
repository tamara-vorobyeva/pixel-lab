import type { Clarification, Criterion } from '../domain/types'
import type { PersonaId } from '../api/types'
import { formatRub } from './dates'

/** Варианты бюджета в ₽ за ночь: демо-цены API идут от ~3 000 (хостелы) до ~23 000 (отели), правило R-49. */
export const BUDGET_OPTIONS = [6000, 12000, 18000]
export const NO_BUDGET = 'none'
export const MAX_BUDGET = 25000
export const MIN_BUDGET = 3000

/**
 * Уточнения только при критическом пробеле (≤ 2): бюджет не назван, персону сервер взял по умолчанию.
 * Без ответа применяется видимое умолчание: «без ограничения» и «Соло» (R-58).
 */
export function deriveClarifications(
  criteria: Criterion[],
  personaSource: PersonaId | 'default' | 'request' | 'query' | null,
  guestAsk: 'family' | 'purpose' | null = null,
): Clarification[] {
  const out: Clarification[] = []
  if (!criteria.some((c) => c.kind === 'budget')) {
    out.push({
      id: 'budget',
      question: 'Максимум в день?',
      options: BUDGET_OPTIONS.map((v) => ({ label: `до ${formatRub(v)}`, value: v })),
      defaultValue: NO_BUDGET,
      defaultLabel: 'без ограничения',
    })
  }
  if (guestAsk === 'family') {
    out.push({
      id: 'family',
      question: 'Похоже, Вы с детьми. Переключить на «Семью»?',
      options: [
        { label: 'Переключить на «Семью»', value: 'family' },
        { label: 'Оставить «Соло»', value: 'solo' },
      ],
      defaultValue: 'solo',
      defaultLabel: 'Соло',
    })
  }
  // «Переключить на Семью?» заменяет общий вопрос о цели поездки: два похожих вопроса подряд не нужны.
  if ((personaSource === 'default' && guestAsk !== 'family') || guestAsk === 'purpose') {
    out.push({
      id: 'purpose',
      question: 'Что за поездка?',
      options: [
        { label: 'Работа', value: 'business' },
        { label: 'Отдых (соло)', value: 'solo' },
        { label: 'С семьёй', value: 'family' },
      ],
      defaultValue: 'solo',
      defaultLabel: 'Отдых (соло)',
    })
  }
  return out
}
