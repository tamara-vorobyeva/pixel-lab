import type {
  AnimPhase,
  Clarification,
  Criterion,
  ErrorKind,
  Persona,
  Phase,
  RankedHotel,
  Relaxation,
} from '../domain/types'
import type { ApiRelaxation } from '../api/types'
import type { PriceCheck } from '../services/search/types'
import { fromApi, guestsLabel, hasImportanceSwitch, labelFor, titleOf } from '../api/mapping'
import type { SearchResponse } from '../api/types'
import { NO_BUDGET, deriveClarifications } from '../services/clarify'

export const FIRST_PAGE = 5

export interface CheckoutState {
  hotelId: string
  step: 'verifying' | 'priceChanged' | 'done'
  oldPrice: number
  newPrice: number
}

/** Ответ поиска, приведённый к виду, удобному состоянию. */
export interface Payload {
  hotels: RankedHotel[]
  found: number
  relaxations: Relaxation[]
  criteria: Criterion[]
  persona: Persona
  personaSource: SearchResponse['persona_source']
  parser: SearchResponse['parser']
}

export interface ConciergeState {
  phase: Phase
  persona: Persona
  personaManual: boolean
  /** Что спросить после правки плашки «гости»: 3+ человек у «Соло» — «Переключить на Семью?», 2 — «Что за поездка?». */
  guestAsk: 'family' | 'purpose' | null
  personaSource: SearchResponse['persona_source'] | null
  parser: SearchResponse['parser'] | null
  transcript: string
  criteria: Criterion[]
  clarifications: Clarification[]
  /** Растёт при любой правке критериев: на экране выдачи запускает пересчёт. */
  rev: number
  anim: AnimPhase
  spinStartedAt: number
  skip: boolean
  progress: number
  status: string
  pending: Payload | null
  /** Все загруженные отели выдачи в порядке сервера: сначала «Подтверждено», затем «Не подтверждено». */
  hotels: RankedHotel[]
  /** Сколько отелей прошло отбор всего (страница может быть неполной). */
  found: number
  relaxations: Relaxation[]
  refreshing: boolean
  /** Плашку поправили без пересчёта (например, бюджет ползунком): подборка устарела, нужна кнопка «Обновить подборку». */
  dirty: boolean
  loadingMore: boolean
  searchId: number
  deckIds: string[]
  cursor: number
  dismissed: string[]
  favorites: string[]
  /** Данные отелей, которые пользователь видел: избранное переживает пересчёт выдачи. */
  known: Record<string, RankedHotel>
  error: ErrorKind | null
  checkout: CheckoutState | null
  checkoutCount: number
  resultsShownAt: number
  /** Идёт диктовка поправки на экране результатов. */
  dictating: boolean
  /** Шаги поиска по мере прихода. */
  steps: string[]
}

export const initialState: ConciergeState = {
  phase: 'idle',
  persona: 'solo',
  personaManual: false,
  guestAsk: null,
  personaSource: null,
  parser: null,
  transcript: '',
  criteria: [],
  clarifications: [],
  rev: 0,
  anim: 'idle',
  spinStartedAt: 0,
  skip: false,
  progress: 0,
  status: '',
  pending: null,
  hotels: [],
  found: 0,
  relaxations: [],
  refreshing: false,
  dirty: false,
  loadingMore: false,
  searchId: 0,
  deckIds: [],
  cursor: 0,
  dismissed: [],
  favorites: [],
  known: {},
  error: null,
  checkout: null,
  checkoutCount: 0,
  resultsShownAt: 0,
  dictating: false,
  steps: [],
}

export type Action =
  | { type: 'LISTEN_START'; mode: 'main' | 'dictate' }
  | { type: 'INTERIM'; text: string }
  | { type: 'INTERPRETED'; criteria: Criterion[]; persona: Persona; personaSource: SearchResponse['persona_source']; parser: SearchResponse['parser'] }
  | { type: 'SPEECH_DONE'; text: string }
  | { type: 'DICTATE_DONE' }
  | { type: 'SPEECH_ERROR'; error: ErrorKind }
  | { type: 'CRITERION_CYCLE'; id: string }
  | { type: 'CRITERION_REMOVE'; id: string }
  | { type: 'CRITERION_SET'; id: string; patch: Partial<Criterion>; silent?: boolean }
  | { type: 'CRITERION_ADD'; criterion: Criterion; silent?: boolean }
  | { type: 'CLARIFY_ANSWER'; id: Clarification['id']; value: number | string }
  | { type: 'CLARIFY_DISMISS'; id: Clarification['id'] }
  | { type: 'APPLY_DEFAULTS' }
  | { type: 'RELAX'; key: string; action: Relaxation['action'] }
  | { type: 'SET_PERSONA'; persona: Persona }
  | { type: 'SEARCH_START'; at: number; refresh: boolean }
  | { type: 'EDIT_SEARCH' }
  | { type: 'BACK_TO_START' }
  | { type: 'RESUME_CLARIFY' }
  | { type: 'RESTORE_RESULTS' }
  | { type: 'REFRESH' }
  | { type: 'CRITERIA_CLEAR' }
  | { type: 'ANIM'; anim: AnimPhase; at: number }
  | { type: 'PROGRESS'; progress: number; status: string }
  | { type: 'SEARCH_OK'; payload: Payload; refresh: boolean; at: number }
  | { type: 'SEARCH_FAIL' }
  | { type: 'MORE_START' }
  | { type: 'MORE_OK'; hotels: RankedHotel[] }
  | { type: 'MORE_FAIL' }
  | { type: 'SKIP' }
  | { type: 'SHOW_RESULTS'; at: number }
  | { type: 'DISMISS' }
  | { type: 'UNDO' }
  | { type: 'NAV'; delta: 1 | -1 }
  | { type: 'GOTO_HOTEL'; id: string }
  | { type: 'FAVORITE'; id: string }
  | { type: 'CHECKOUT_OPEN'; hotelId: string; price: number }
  | { type: 'CHECKOUT_VERIFIED'; check: PriceCheck }
  | { type: 'CHECKOUT_CONFIRM' }
  | { type: 'CHECKOUT_CLOSE' }
  | { type: 'RESET' }

export const relaxationFrom = (r: ApiRelaxation): Relaxation => ({
  key: r.key,
  action: r.action,
  found: r.found_if_relaxed,
  few: r.found_if_relaxed < 3,
  label:
    r.action === 'remove'
      ? `Убрать условие «${labelFor(r.key, undefined)}»`
      : r.key === 'budget'
        ? 'Сделать бюджет желательным, а не обязательным'
        : `Сделать «${titleOf(r.key)}» желательным, а не обязательным`,
})

export function payloadFrom(res: SearchResponse): Payload {
  return {
    hotels: [...res.confirmed, ...res.not_confirmed],
    found: res.found,
    relaxations: res.relaxations.map(relaxationFrom),
    criteria: res.criteria.map(fromApi),
    persona: res.persona,
    personaSource: res.persona_source,
    parser: res.parser,
  }
}

const index = (list: RankedHotel[]): Record<string, RankedHotel> => Object.fromEntries(list.map((h) => [h.hotel_id, h]))

function buildDeck(hotels: RankedHotel[]): string[] {
  return hotels.slice(0, FIRST_PAGE).map((h) => h.hotel_id)
}

function applyPayload(state: ConciergeState, p: Payload, at: number): ConciergeState {
  const has = p.hotels.length > 0
  return {
    ...state,
    phase: has ? 'results' : 'empty',
    anim: 'idle',
    pending: null,
    refreshing: false,
    hotels: p.hotels,
    found: p.found,
    relaxations: p.relaxations,
    criteria: withPersonaGuests(p.criteria, state.personaManual ? state.persona : p.persona),
    persona: state.personaManual ? state.persona : p.persona,
    // Персона уходит в поиск явно (источник «запрос» сервера), поэтому настоящий источник берём из состояния.
    personaSource: state.personaSource ?? p.personaSource,
    parser: p.parser,
    known: { ...state.known, ...index(p.hotels) },
    deckIds: buildDeck(p.hotels),
    steps: [],
    cursor: 0,
    dismissed: [],
    resultsShownAt: at,
  }
}

/**
 * Человек поправил плашку «гости» у «Соло» (на экране плашек; на выдаче персона закреплена): плашки главнее слов, поэтому
 * по числу задаём вопрос. 3 и больше — «Похоже, Вы с детьми. Переключить на „Семью“?», 2 — «Что за поездка?», 1 — ничего.
 */
function askAfterGuests(state: ConciergeState, id: string, value: unknown): Pick<ConciergeState, 'guestAsk' | 'clarifications'> | Record<string, never> {
  if (id !== 'guests' || typeof value !== 'number') return {}
  if (state.phase === 'results' || state.phase === 'empty' || state.persona !== 'solo') return {}
  const guestAsk: ConciergeState['guestAsk'] = value >= 3 ? 'family' : value === 2 ? 'purpose' : null
  // Прежние ответы на эти вопросы устарели: число поменялось, спрашиваем заново.
  const kept = { ...state, guestAsk, clarifications: state.clarifications.filter((c) => c.id !== 'family' && !(c.id === 'purpose' && state.personaSource !== 'default')) }
  return { guestAsk, clarifications: refreshClarifications(kept, state.criteria, state.personaSource) }
}

/** Пересчитать уточнения после изменения критериев; уже отвеченные остаются. */
function refreshClarifications(state: ConciergeState, criteria: Criterion[], personaSource: ConciergeState['personaSource']): Clarification[] {
  const fresh = deriveClarifications(criteria, state.personaManual ? 'request' : personaSource, state.guestAsk)
  return fresh.map((c) => {
    const old = state.clarifications.find((x) => x.id === c.id)
    return old?.answered !== undefined ? { ...c, answered: old.answered } : c
  })
}

function cycleImportance(c: Criterion): Criterion {
  if (!hasImportanceSwitch(c.kind)) return c
  if (c.importance === 'assumed') return { ...c, importance: 'must' }
  return { ...c, importance: c.importance === 'must' ? 'wish' : 'must' }
}

/** Гостей по умолчанию у персоны (registry/personas): у «Семьи» 3. Сервер оставляет прежнее умолчание при смене персоны, поэтому подменяем здесь. */
const DEFAULT_GUESTS: Record<Persona, number> = { business: 1, family: 3, solo: 1 }

/** Умолчание «гости» следует за персоной; названное пользователем число не трогаем. */
function withPersonaGuests(criteria: Criterion[], persona: Persona): Criterion[] {
  const n = DEFAULT_GUESTS[persona]
  return criteria.map((c) => (c.kind === 'guests' && c.importance === 'assumed' && c.value !== n ? { ...c, value: n, label: guestsLabel(n) } : c))
}

const upsert = (list: Criterion[], c: Criterion): Criterion[] =>
  list.some((x) => x.id === c.id) ? list.map((x) => (x.id === c.id ? c : x)) : [...list, c]

export function reducer(state: ConciergeState, a: Action): ConciergeState {
  switch (a.type) {
    case 'LISTEN_START':
      return {
        ...state,
        phase: state.phase === 'results' || a.mode === 'dictate' ? state.phase : 'listening',
        transcript: '',
        error: null,
        dictating: a.mode === 'dictate',
      }
    case 'INTERIM':
      return { ...state, transcript: a.text }
    case 'INTERPRETED': {
      // Плашки появляются во время речи и ввода; на экране выдачи правка запускает пересчёт (rev).
      // Слова запроса — главный источник: «с детьми» переключает персону даже после ручного выбора и держится, пока слова не назвали другую.
      const fromWords = a.personaSource === 'query'
      const keepWords = !fromWords && !state.personaManual && state.personaSource === 'query'
      const persona = fromWords ? a.persona : state.personaManual || keepWords ? state.persona : a.persona
      const personaSource = fromWords || keepWords ? 'query' : a.personaSource
      const personaManual = fromWords ? false : state.personaManual
      const stage = state.phase !== 'results' && state.phase !== 'empty'
      return {
        ...state,
        criteria: withPersonaGuests(a.criteria, persona),
        persona,
        personaManual,
        personaSource,
        parser: a.parser,
        clarifications: stage ? refreshClarifications({ ...state, personaManual }, a.criteria, personaSource) : state.clarifications,
        rev: stage ? state.rev : state.rev + 1,
      }
    }
    case 'SPEECH_DONE':
      return {
        ...state,
        phase: 'clarifying',
        transcript: a.text,
        clarifications: refreshClarifications(state, state.criteria, state.personaSource),
        error: null,
      }
    case 'DICTATE_DONE':
      return { ...state, transcript: '', dictating: false }
    case 'SPEECH_ERROR':
      if (state.phase === 'results') return { ...state, dictating: false, error: a.error }
      // Уже распознанное остаётся в поле: ничего из сказанного не пропадает.
      return { ...state, phase: 'error', error: a.error, anim: 'idle', dictating: false }
    case 'CRITERION_CYCLE':
      return { ...state, criteria: state.criteria.map((c) => (c.id === a.id ? cycleImportance(c) : c)), rev: state.rev + 1 }
    case 'CRITERION_REMOVE': {
      const criteria = state.criteria.filter((c) => c.id !== a.id)
      return { ...state, criteria, clarifications: refreshClarifications(state, criteria, state.personaSource), rev: state.rev + 1 }
    }
    case 'CRITERION_SET':
      return {
        ...state,
        criteria: state.criteria.map((c) => (c.id === a.id ? { ...c, ...a.patch } : c)),
        rev: a.silent ? state.rev : state.rev + 1,
        dirty: a.silent ? true : state.dirty,
        ...askAfterGuests(state, a.id, a.patch.value),
      }
    case 'CRITERION_ADD':
      return { ...state, criteria: upsert(state.criteria, a.criterion), rev: a.silent ? state.rev : state.rev + 1, dirty: a.silent ? true : state.dirty }
    case 'CLARIFY_ANSWER': {
      let criteria = state.criteria
      let persona = state.persona
      let personaManual = state.personaManual
      if (a.id === 'budget' && typeof a.value === 'number') {
        criteria = upsert(criteria, { id: 'budget', kind: 'budget', label: labelFor('budget', a.value), importance: 'must', value: a.value })
      } else if (a.id === 'purpose' || a.id === 'family') {
        persona = a.value as Persona
        personaManual = true
      }
      return {
        ...state,
        criteria: withPersonaGuests(criteria, persona),
        persona,
        personaManual,
        clarifications: state.clarifications.map((c) => (c.id === a.id ? { ...c, answered: a.value } : c)),
        rev: state.rev + 1,
      }
    }
    case 'CLARIFY_DISMISS': {
      const q = state.clarifications.find((c) => c.id === a.id)
      if (!q || q.answered !== undefined) return state
      return {
        ...state,
        persona: q.id === 'purpose' ? (q.defaultValue as Persona) : state.persona,
        criteria: q.id === 'purpose' ? withPersonaGuests(state.criteria, q.defaultValue as Persona) : state.criteria,
        clarifications: state.clarifications.map((c) => (c.id === a.id ? { ...c, answered: c.defaultValue } : c)),
      }
    }
    case 'APPLY_DEFAULTS':
      // Неотвеченные уточнения закрываются видимыми умолчаниями: «без ограничения» и «Соло» (ничего добавлять не нужно).
      return {
        ...state,
        clarifications: state.clarifications.map((c) => (c.answered === undefined ? { ...c, answered: c.defaultValue ?? NO_BUDGET } : c)),
      }
    case 'RELAX': {
      const criteria =
        a.action === 'remove'
          ? state.criteria.filter((c) => c.id !== a.key)
          : state.criteria.map((c) => (c.id === a.key ? { ...c, importance: 'wish' as const } : c))
      return { ...state, criteria, rev: state.rev + 1 }
    }
    case 'SET_PERSONA':
      return { ...state, persona: a.persona, personaManual: true, criteria: withPersonaGuests(state.criteria, a.persona), rev: state.rev + 1 }
    case 'CRITERIA_CLEAR':
      return { ...state, criteria: [], clarifications: [] }
    case 'REFRESH':
      return { ...state, rev: state.rev + 1 }
    case 'EDIT_SEARCH':
      // Возврат к плашкам и полю запроса: критерии и текст сохраняются.
      return { ...state, phase: 'clarifying', anim: 'idle', error: null }
    case 'BACK_TO_START':
      // «Назад» из плашек: стартовый экран с тем же текстом и плашками, ничего не сбрасывается.
      return state.phase === 'clarifying' ? { ...state, phase: 'idle', anim: 'idle', error: null } : state
    case 'RESUME_CLARIFY':
      return state.phase === 'idle' && state.criteria.length > 0
        ? { ...state, phase: 'clarifying', clarifications: refreshClarifications(state, state.criteria, state.personaSource), error: null }
        : state
    case 'RESTORE_RESULTS':
      // «Вперёд» к выдаче: прежняя подборка, плашки могли измениться — тихий пересчёт.
      return state.phase === 'clarifying' && state.hotels.length > 0 ? { ...state, phase: 'results', rev: state.rev + 1 } : state
    case 'SEARCH_START':
      return a.refresh
        ? { ...state, refreshing: true, dirty: false, searchId: state.searchId + 1 }
        : {
            ...state,
            dirty: false,
            phase: 'searching',
            anim: 'gather',
            skip: false,
            pending: null,
            progress: 0,
            status: 'Разбираю запрос…',
            steps: [],
            refreshing: false,
            searchId: state.searchId + 1,
            error: null,
            // Новый поиск — новая демо-сессия оплаты: смена цены снова покажется при первой брони.
            checkoutCount: 0,
          }
    case 'ANIM':
      return { ...state, anim: a.anim, spinStartedAt: a.anim === 'spin' ? a.at : state.spinStartedAt }
    case 'PROGRESS':
      return {
        ...state,
        progress: a.progress,
        status: a.status,
        steps: state.steps.includes(a.status) ? state.steps : [...state.steps, a.status],
      }
    case 'SEARCH_OK':
      // Обновление выдачи применяется сразу; первый поиск ждёт, пока анимация доведёт шар до острова.
      return a.refresh ? applyPayload(state, a.payload, a.at) : { ...state, pending: a.payload }
    case 'SEARCH_FAIL':
      return { ...state, phase: state.refreshing ? state.phase : 'error', error: 'search_failed', anim: 'idle', refreshing: false }
    case 'MORE_START':
      return { ...state, loadingMore: true }
    case 'MORE_OK': {
      const ids = new Set(state.hotels.map((h) => h.hotel_id))
      const fresh = a.hotels.filter((h) => !ids.has(h.hotel_id))
      return {
        ...state,
        loadingMore: false,
        hotels: [...state.hotels, ...fresh],
        deckIds: [...state.deckIds, ...fresh.map((h) => h.hotel_id)],
        known: { ...state.known, ...index(fresh) },
      }
    }
    case 'MORE_FAIL':
      return { ...state, loadingMore: false }
    case 'SKIP':
      return { ...state, skip: true }
    case 'SHOW_RESULTS':
      return state.pending ? applyPayload(state, state.pending, a.at) : state
    case 'DISMISS':
      return {
        ...state,
        dismissed: [...state.dismissed, state.deckIds[state.cursor]],
        cursor: Math.min(state.cursor + 1, state.deckIds.length),
      }
    case 'GOTO_HOTEL': {
      // Перейти в карточку отеля из сравнения или избранного: отель уже в колоде — встаём на него; нет (прежняя выдача) — добавляем в конец колоды.
      const at = state.deckIds.indexOf(a.id)
      if (at >= 0) return { ...state, cursor: at }
      const known = state.known[a.id]
      if (!known) return state
      const hotels = state.hotels.some((h) => h.hotel_id === a.id) ? state.hotels : [...state.hotels, known]
      return { ...state, hotels, deckIds: [...state.deckIds, a.id], cursor: state.deckIds.length }
    }
    case 'NAV':
      return { ...state, cursor: Math.max(0, Math.min(state.cursor + a.delta, state.deckIds.length)) }
    case 'UNDO':
      return state.cursor === 0 ? state : { ...state, cursor: state.cursor - 1, dismissed: state.dismissed.slice(0, -1) }
    case 'FAVORITE':
      return {
        ...state,
        favorites: state.favorites.includes(a.id) ? state.favorites.filter((x) => x !== a.id) : [...state.favorites, a.id],
      }
    case 'CHECKOUT_OPEN':
      return { ...state, phase: 'checkout', checkout: { hotelId: a.hotelId, step: 'verifying', oldPrice: a.price, newPrice: a.price } }
    case 'CHECKOUT_VERIFIED':
      return state.checkout
        ? {
            ...state,
            checkoutCount: state.checkoutCount + 1,
            checkout: {
              ...state.checkout,
              step: a.check.priceChanged ? 'priceChanged' : 'done',
              oldPrice: a.check.oldPrice,
              newPrice: a.check.newPrice,
            },
          }
        : state
    case 'CHECKOUT_CONFIRM':
      return state.checkout ? { ...state, checkout: { ...state.checkout, step: 'done' } } : state
    case 'CHECKOUT_CLOSE':
      return { ...state, phase: 'results', checkout: null }
    case 'RESET':
      return { ...initialState, persona: state.persona, personaManual: state.personaManual, searchId: state.searchId, favorites: state.favorites, known: state.known }
  }
}
