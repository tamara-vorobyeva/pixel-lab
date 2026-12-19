import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react'
import { useReducedMotion } from 'motion/react'
import type { AnimPhase, Criterion, ErrorKind, Persona, RankedHotel } from '../domain/types'
import type { ApiCriterion, SearchResponse } from '../api/types'
import { api } from '../api/client'
import { fromApi, guestsLabel, isBaseKey, parseGuests, rememberRegistryTitles, rememberTitles, toApi } from '../api/mapping'
import { PERSONA_COPY } from '../services/ranking/personas'
import { DemoAvailabilityChecker } from '../services/search/demoSearch'
import { ScriptedDemoProvider } from '../services/speech/scripted'
import type { SpeechErrorKind, SpeechProvider } from '../services/speech/types'
import { WebSpeechProvider } from '../services/speech/webSpeech'
import { track } from '../services/analytics/track'
import { FIRST_PAGE, initialState, payloadFrom, reducer } from './searchMachine'

type ListenMode = 'main' | 'dictate'

/** Не короче этого шар «ищет»: иначе шаги мелькают и их не прочитать. Покрывает и холодный старт сервера. */
const SEARCH_MIN_MS = 5000
/** Обновление подборки: не мгновенно, чтобы было видно «Обновляю…» и смену выдачи. */
const REFRESH_MIN_MS = 700
/** Шаги поиска по реальным этапам работы сервера: разбор → отбор → сверка с источниками → ранжирование. */
const SEARCH_STEPS = [
  'Разбираю запрос…',
  'Отбираю отели в круге 1 км у Hackescher Markt…',
  'Сверяю данные с источниками…',
  'Ранжирую под Вашу персону…',
]
/** Пауза после последнего слова, после которой запрос уходит на разбор (плашки появляются по ходу речи и ввода). */
const LIVE_DEBOUNCE_MS = 400

/** Чем демо дополняет голосовую фразу текстом: ни в одном из примеров персон этого нет, поэтому плашка «Еда допоздна» появляется у всех. */
const DEMO_EXTRA = 'и кафе рядом, открытые допоздна'
const DEMO_WORD_MS = 380
/** Отель с настоящим конфликтом шумовой карты и OSM (R-37) и ответом имитированного отельера: его показывает демо. */
const DEMO_CONFLICT_HOTEL = 'osm_node_11690717085'
export const DEMO_STEPS = 11
/** Что подсвечивать на втором экране во время шага демо. */
export type DemoFocus = 'card' | 'evidence' | 'tradeoff' | 'panel'
/** Часть демо: главный путь (одна фраза → подборка) или запасной (правка плашек). */
export type DemoPart = 'main' | 'fix' | 'how'
export interface DemoNote {
  step: number
  text: string
  focus?: DemoFocus
  part?: DemoPart
  /** Пока подпись с этим отелем на экране, открыто его окно «подробнее» (отеля может не быть в подборке). */
  hotel?: RankedHotel
}
export const demoLabel = (n: DemoNote) => (n.part === 'fix' ? 'Если нужно поправить' : n.part === 'how' ? 'Откуда система это знает' : n.part === 'main' ? 'Главный путь' : 'Демо')

const join = (a: string, b: string) => (a && b ? `${a.trimEnd()} ${b}` : a || b)
/** Во время речи и ввода разбираем только законченные слова: «метр» не должно стать плашкой раньше «метро». */
const SPEECH_ERROR_OF: Record<SpeechErrorKind, ErrorKind> = {
  not_allowed: 'speech_denied',
  unsupported: 'speech_unsupported',
  network: 'speech_network',
  no_mic: 'speech_no_mic',
  no_speech: 'speech_empty',
  unknown: 'speech_empty',
}

const wholeWords = (s: string) => s.slice(0, s.lastIndexOf(' ') + 1)

/** Ошибка поиска один раз за сессию по ?simulate=error — для проверки экрана ошибки. */
let failedOnce = false

/**
 * Оркестрация: речь/текст → плашки (API) → уточнения → поиск → анимация → результаты.
 * Внутри нет визуальной логики: анимация получает только фазу и критерии.
 */
export function useConcierge() {
  const [state, dispatch] = useReducer(reducer, initialState)
  const [demoNote, setDemoNote] = useState<DemoNote | null>(null)
  /** Демо идёт: персоны «Бизнес» и «Семья» в шапке отключены, активна «Соло». */
  const [demoActive, setDemoActive] = useState(false)
  const stateRef = useRef(state)
  stateRef.current = state
  const reduced = useReducedMotion() ?? false

  const providers = useMemo(
    () => ({
      speech: new WebSpeechProvider(),
      demo: new ScriptedDemoProvider(PERSONA_COPY.solo.example, DEMO_WORD_MS),
      checker: new DemoAvailabilityChecker(),
    }),
    [],
  )
  const activeSpeech = useRef<SpeechProvider | null>(null)
  // Долгое нажатие во время записи: как только речь распознана, сразу запускаем поиск.
  const launchAfterSpeech = useRef(false)
  // Текст из поля ввода, который диктовка дополняет.
  const prefixRef = useRef('')
  const speechSupported = useMemo(() => providers.speech.isSupported(), [providers])

  /* ---------- Разбор запроса: один конвейер для голоса и текста ---------- */

  /** Часть текста поля, уже отправленная на разбор. Новый разбор берёт только добавленное. */
  const sentRef = useRef('')
  /** Текст, по которому пользователь последний раз видел плашки после стрелки или речи: изменился — стрелка снова только показывает плашки, поиск не запускает. */
  const shownRef = useRef('')
  /** Есть ли среди плашек то, что назвал пользователь (а не умолчания персоны). */
  const meaningful = useRef(false)
  const chain = useRef<Promise<void>>(Promise.resolve())
  const timer = useRef<number | null>(null)

  /** Запрос на разбор: без плашек — новый поиск, с плашками — «поправка» (сервер сохраняет правки пользователя). */
  const guestsHeard = useRef<number | null>(null)
  const resetGen = useRef(0)
  const callInterpret = useCallback(async (delta: string, full = delta, fresh = false): Promise<void> => {
    const s = stateRef.current
    const base = fresh ? [] : s.criteria.map(toApi)
    const gen = resetGen.current
    const res = await api.search({
      text: delta,
      criteria: base.length ? base : undefined,
      persona: s.personaManual ? s.persona : null,
      limit: 1,
    })
    rememberTitles([...res.confirmed, ...res.not_confirmed])
    // Пока шёл разбор, запрос сбросили (новая персона, повторное демо): запоздавший ответ плашек не возвращает.
    if (gen !== resetGen.current) return
    if (fresh) {
      meaningful.current = false
      guestsHeard.current = null
    }
    if (res.criteria.some((c) => c.importance !== 'default')) meaningful.current = true
    let criteria = res.criteria.map(fromApi)
    // Число гостей берём из всего текста: слова приходят по частям, и «4» с «человек» могут попасть в разные разборы.
    const n = parseGuests(full)
    if (n !== null && n !== guestsHeard.current) {
      guestsHeard.current = n
      const g: Criterion = { id: 'guests', kind: 'guests', label: guestsLabel(n), importance: 'wish', value: n, heard: full }
      criteria = criteria.some((c) => c.kind === 'guests') ? criteria.map((c) => (c.kind === 'guests' ? g : c)) : [...criteria, g]
      meaningful.current = true
    }
    dispatch({ type: 'INTERPRETED', criteria, persona: res.persona, personaSource: res.persona_source, parser: res.parser })
  }, [])

  /** Разобрать поле целиком; final=false — только законченные слова. Вызовы идут по очереди. */
  const interpretField = useCallback(
    (full: string, final: boolean): Promise<void> => {
      chain.current = chain.current
        .then(async () => {
          const text = final ? full.trim() : wholeWords(full)
          const sent = sentRef.current
          // Текст стёрли целиком: плашки, выведенные из него, уходят.
          if (!text) {
            if (sent) {
              sentRef.current = ''
              meaningful.current = false
              guestsHeard.current = null
              dispatch({ type: 'CRITERIA_CLEAR' })
            }
            return
          }
          // Текст правили в середине или стёрли часть: разбираем заново, а не дописываем к прежним плашкам.
          const edited = sent !== '' && !text.startsWith(sent)
          const delta = (edited ? text : text.slice(sent.length)).trim()
          if (!delta) {
            sentRef.current = text
            return
          }
          await callInterpret(delta, text, edited)
          sentRef.current = text
        })
        .catch((e: unknown) => console.warn('interpret failed', e))
      return chain.current
    },
    [callInterpret],
  )

  /** Плашки по ходу речи и ввода: не чаще одного запроса за LIVE_DEBOUNCE_MS. */
  const scheduleLive = useCallback(
    (full: string) => {
      if (timer.current !== null) window.clearTimeout(timer.current)
      timer.current = window.setTimeout(() => {
        timer.current = null
        void interpretField(full, false)
      }, LIVE_DEBOUNCE_MS)
    },
    [interpretField],
  )
  const cancelLive = () => {
    if (timer.current !== null) window.clearTimeout(timer.current)
    timer.current = null
  }

  /* ---------- Поиск (параллельно анимации) ---------- */

  const runSearch = useCallback(async (offset: number, limit: number | undefined, signal: AbortSignal): Promise<SearchResponse> => {
    if (!failedOnce && new URLSearchParams(location.search).get('simulate') === 'error') {
      failedOnce = true
      throw new Error('Демо-сбой поиска')
    }
    const s = stateRef.current
    const criteria: ApiCriterion[] = s.criteria.map(toApi)
    // Сервер требует text или criteria: пустой список заменяем умолчанием «1 гость».
    if (criteria.length === 0) criteria.push({ key: 'guests', value: 1, importance: 'default', source_text: '' })
    const res = await api.search({ criteria, persona: s.persona, limit, offset }, signal)
    rememberTitles([...res.confirmed, ...res.not_confirmed])
    return res
  }, [])

  // Названия характеристик из реестра, один раз при старте; при ошибке остаются ключи и названия из columns.
  useEffect(() => {
    api.characteristics().then(rememberRegistryTitles).catch(() => {})
  }, [])

  useEffect(() => {
    if (state.searchId === 0) return
    const ctrl = new AbortController()
    const refresh = stateRef.current.refreshing
    // Первый поиск идёт не меньше SEARCH_MIN_MS: шаги сменяются по таймеру, чтобы их можно было прочитать.
    const timers: number[] = []
    const minWait = refresh
      ? new Promise<void>((resolve) => window.setTimeout(resolve, REFRESH_MIN_MS))
      : new Promise<void>((resolve) => {
          SEARCH_STEPS.forEach((status, i) => {
            timers.push(window.setTimeout(() => dispatch({ type: 'PROGRESS', progress: i / SEARCH_STEPS.length, status }), (i * SEARCH_MIN_MS) / SEARCH_STEPS.length))
          })
          timers.push(window.setTimeout(resolve, SEARCH_MIN_MS))
        })
    Promise.all([runSearch(0, FIRST_PAGE, ctrl.signal), minWait])
      .then(([res]) => dispatch({ type: 'SEARCH_OK', payload: payloadFrom(res), refresh, at: Date.now() }))
      .catch((e: unknown) => {
        if (e instanceof DOMException && e.name === 'AbortError') return
        console.error('search failed', e)
        dispatch({ type: 'SEARCH_FAIL' })
      })
    return () => {
      ctrl.abort()
      timers.forEach((t) => window.clearTimeout(t))
    }
  }, [state.searchId, runSearch])

  /* ---------- Выдача и пустой экран: правка плашки сразу пересчитывает выдачу (R-50) ---------- */

  useEffect(() => {
    const p = stateRef.current.phase
    if (p !== 'results' && p !== 'empty') return
    const t = setTimeout(() => dispatch({ type: 'SEARCH_START', at: Date.now(), refresh: true }), 250)
    return () => clearTimeout(t)
  }, [state.rev])

  const loadMore = useCallback(() => {
    const s = stateRef.current
    if (s.loadingMore) return
    dispatch({ type: 'MORE_START' })
    // Каждое нажатие «Другие отели» добавляет следующую подборку из FIRST_PAGE отелей: вторая, третья и так далее.
    runSearch(s.hotels.length, FIRST_PAGE, new AbortController().signal)
      .then((res) => dispatch({ type: 'MORE_OK', hotels: [...res.confirmed, ...res.not_confirmed] }))
      .catch(() => dispatch({ type: 'MORE_FAIL' }))
  }, [runSearch])

  /* ---------- Речь ---------- */

  const finishSpeech = useCallback(
    async (spoken: string, mode: ListenMode) => {
      const clean = spoken.trim()
      if (!clean) {
        launchAfterSpeech.current = false
        dispatch({ type: 'SPEECH_ERROR', error: 'speech_empty' })
        return
      }
      track('query_submitted', { mode, chars: clean.length })
      if (mode === 'dictate') {
        // Поправка на экране выдачи: названный критерий заменяет такой же, остальные не меняются (R-54).
        const before = stateRef.current.criteria
        try {
          await callInterpret(clean)
        } catch (e) {
          console.warn('dictate failed', e)
          dispatch({ type: 'SPEECH_ERROR', error: 'speech_empty' })
          return
        }
        void before
        dispatch({ type: 'DICTATE_DONE' })
        return
      }
      const text = join(prefixRef.current.trim(), clean)
      cancelLive()
      shownRef.current = text.trim()
      dispatch({ type: 'SPEECH_DONE', text })
      await interpretField(text, true)
      if (!meaningful.current) {
        launchAfterSpeech.current = false
        dispatch({ type: 'SPEECH_ERROR', error: 'speech_empty' })
        return
      }
      if (launchAfterSpeech.current) {
        launchAfterSpeech.current = false
        dispatch({ type: 'APPLY_DEFAULTS' })
        dispatch({ type: 'SEARCH_START', at: Date.now(), refresh: false })
      }
    },
    [callInterpret, interpretField],
  )

  const listen = useCallback(
    (provider: SpeechProvider, mode: ListenMode) => {
      if (!provider.isSupported()) {
        dispatch({ type: 'SPEECH_ERROR', error: 'speech_unsupported' })
        return
      }
      activeSpeech.current?.stop()
      activeSpeech.current = provider
      launchAfterSpeech.current = false
      dispatch({ type: 'LISTEN_START', mode })
      provider.start({
        onInterim: (text) => {
          dispatch({ type: 'INTERIM', text })
          // Плашки появляются по ходу речи (основной сценарий). Поправку на выдаче разбираем в конце фразы.
          if (mode === 'main') scheduleLive(join(prefixRef.current.trim(), text))
        },
        onFinal: (text) => void finishSpeech(text, mode),
        onError: (kind) =>
          dispatch({
            type: 'SPEECH_ERROR',
            error: SPEECH_ERROR_OF[kind],
          }),
      })
    },
    [finishSpeech, scheduleLive],
  )

  const startListening = useCallback((mode: ListenMode = 'main') => listen(providers.speech, mode), [listen, providers])
  const stopListening = useCallback(() => activeSpeech.current?.stop(), [])

  /** Набор текста руками: плашки появляются так же, как при речи. */
  const typeText = useCallback(
    (full: string) => {
      if (stateRef.current.phase === 'searching') return
      scheduleLive(full)
    },
    [scheduleLive],
  )

  /**
   * Стрелка у поля / Enter. Как после голоса: сначала плашки и уточнения («Вот что я понял»), второе нажатие — поиск.
   * direct — долгое нажатие на микрофон: сразу искать.
   */
  const launch = useCallback(
    async (text: string, direct = false) => {
      const clean = text.trim()
      if (!clean && stateRef.current.criteria.length === 0) return
      cancelLive()
      // Текст, которого ещё не было в разборе (дописанный после голоса или набранный быстро): сначала плашки, поиск — следующим нажатием.
      const fresh = clean !== '' && clean !== shownRef.current.trim()
      if (clean) {
        track('query_submitted', { mode: 'text', chars: clean.length })
        await interpretField(clean, true)
      }
      const s = stateRef.current
      if (!direct && fresh && s.phase === 'clarifying') {
        shownRef.current = clean
        dispatch({ type: 'SPEECH_DONE', text: clean })
        return
      }
      if (!direct && s.phase !== 'clarifying') {
        if (!meaningful.current && s.criteria.every((c) => c.importance === 'assumed')) {
          dispatch({ type: 'SPEECH_ERROR', error: 'speech_empty' })
          return
        }
        shownRef.current = clean
        dispatch({ type: 'SPEECH_DONE', text: clean })
        return
      }
      dispatch({ type: 'APPLY_DEFAULTS' })
      dispatch({ type: 'SEARCH_START', at: Date.now(), refresh: false })
    },
    [interpretField],
  )

  const stopAndLaunch = useCallback(() => {
    launchAfterSpeech.current = true
    activeSpeech.current?.stop()
  }, [])

  /**
   * Демо от начала до конца без участия пользователя: фраза проговаривается, плашки меняют важность,
   * уточнения принимают значения по умолчанию, затем запускается поиск (как второе нажатие на стрелку).
   * Если запрос сбросили или пользователь запустил поиск сам, сценарий останавливается.
   */
  const playDemo = useCallback(() => {
    // Демо одно, сценарий «Соло» (основной, R-12): персона наверху переключается на «Соло», фраза всегда его.
    dispatch({ type: 'SET_PERSONA', persona: 'solo' })
    setDemoActive(true)
    providers.demo.setPhrase(PERSONA_COPY.solo.example)
    const gen = resetGen.current
    const extra = DEMO_EXTRA
    // Прежний сценарий (плашки до поиска) — по ?demo=classic; основной — «один шаг»: фраза → подборка, правка после выдачи.
    const classic = new URLSearchParams(location.search).get('demo') === 'classic'
    setDemoNote(classic
      ? { step: 1, text: 'Расскажите, что ищете, обычными словами. Сейчас фразу произносит демо и слова появляются в текстовом поле.' }
      : { step: 1, part: 'main', text: 'Один шаг: скажите, что хотите, обычными словами — и подборка готова. Ничего настраивать не нужно. Сейчас фразу произносит демо.' })
    listen(providers.demo, 'main')
    const alive = () => gen === resetGen.current && ['listening', 'clarifying'].includes(stateRef.current.phase)
    const pause = async (ms: number) => {
      await new Promise((r) => window.setTimeout(r, ms))
      return alive()
    }
    const note = (step: number, text: string, focus?: DemoFocus, part?: DemoPart) => setDemoNote({ step, text, focus, part })
    const named = () => stateRef.current.criteria.filter((c) => !isBaseKey(c.kind) && c.importance !== 'assumed').map((c) => c.id)
    // Ставит важность плашки, нажимая на неё, как пользователь (порядок: желательно → обязательно → по умолчанию).
    const setImportance = async (id: string, target: 'must' | 'wish') => {
      for (let i = 0; i < 3; i++) {
        if (stateRef.current.criteria.find((c) => c.id === id)?.importance === target) return
        dispatch({ type: 'CRITERION_CYCLE', id })
        await new Promise((r) => window.setTimeout(r, 80))
      }
    }
    // Показывает нажатие по-настоящему: рамка на плашке, открывается окно, рамка на переключателе, смена важности, окно закрывается.
    // Если плашки или переключателя нет на экране, важность ставится напрямую.
    const tapImportance = async (id: string, target: 'must' | 'wish', sleep: (ms: number) => Promise<boolean>): Promise<boolean> => {
      const tag = document.querySelector<HTMLElement>(`[data-criterion-id="${id}"]`)
      const label = tag?.querySelector<HTMLElement>('button')
      if (!tag || !label) {
        await setImportance(id, target)
        return true
      }
      tag.setAttribute('data-demo-tap', '')
      try {
        if (!(await sleep(1200))) return false
        label.click()
        if (!(await sleep(1800))) return false
        const wanted = target === 'must' ? 'Обязательно' : 'Желательно'
        const item = [...document.querySelectorAll<HTMLElement>('[aria-label="Важность"] button')].find((b) => b.textContent?.trim() === wanted)
        if (!item) {
          await setImportance(id, target)
          label.click()
          return true
        }
        tag.removeAttribute('data-demo-tap')
        item.setAttribute('data-demo-tap', '')
        if (!(await sleep(1500))) return false
        item.click()
        item.removeAttribute('data-demo-tap')
        tag.setAttribute('data-demo-tap', '')
        // Окно остаётся открытым: видно, как плашка поменяла вид.
        if (!(await sleep(2800))) return false
        label.click()
        return await sleep(500)
      } finally {
        tag.removeAttribute('data-demo-tap')
        document.querySelector<HTMLElement>('[data-demo-tap]')?.removeAttribute('data-demo-tap')
      }
    }
    const runClassic = async () => {
      try {
        // Ждём конец фразы и разбор: плашки готовы, экран «Вот что я понял».
        for (let i = 0; i < 300 && stateRef.current.phase !== 'clarifying'; i++) {
          if (!(await pause(100))) return
        }
        await chain.current
        note(2, 'Система разложила вашу речь на плашки.\nКаждая плашка - одно Ваше условие, или критерий:\n• Тишина ночью\n• Сторона номера: Двор или улица\n• Шумоизоляция\n• Ночной транспорт\n• Еда допоздна\n• Офисы и коворкинги\n• Парк рядом\n• kids-friendly\nПри этом «бюджет» и «даты» здесь имеют фиктивные значения.')
        if (!(await pause(5500))) return

        // Дополнение текстом: набираем в поле, как рукой.
        note(3, `Голосовой запрос можно дополнить текстом. Допишем в текстовом поле: «${extra}».`)
        if (!(await pause(2500))) return
        const base = stateRef.current.transcript.trimEnd()
        const before = stateRef.current.criteria.length
        for (let n = 3; n < extra.length + 3; n += 3) {
          dispatch({ type: 'SPEECH_DONE', text: `${base} ${extra.slice(0, n)}` })
          if (!(await pause(120))) return
        }
        const full = `${base} ${extra}`
        dispatch({ type: 'SPEECH_DONE', text: full })
        await interpretField(full, true)
        if (!(await pause(500))) return
        note(3, stateRef.current.criteria.length > before ? 'Готово: по дописанному тексту появилась новая плашка.' : 'Готово: дописанное система тоже учла.')
        if (!(await pause(4500))) return

        // Важность: обязательно / желательно.
        const [first, second] = named()
        if (first) {
          note(4, 'Нажмите на плашку, чтобы выбрать важность. Смотрите на подсвеченную плашку: сейчас её нажмёт демо.')
          if (!(await pause(3000))) return
          if (!(await tapImportance(first, 'must', pause))) return
          note(4, 'Нажмите на плашку, если нужно скорректировать значение. Плашка стала залитой — это «Обязательно»: отели, которые не подходят, будут исключены из подборки.')
          if (!(await pause(5500))) return
        }
        if (second) {
          note(4, 'Теперь вторая плашка. Сначала сделаем её тоже «Обязательно»…')
          if (!(await tapImportance(second, 'must', pause))) return
          if (!(await pause(2000))) return
          note(4, 'Назад. А теперь вернем «желательно» - это контур вместо заливки. Такой отель останется в подборке, но попадет вниз, если значение низкое.')
          if (!(await tapImportance(second, 'wish', pause))) return
          if (!(await pause(5000))) return
        }

        // Уточнения: «Пропустить» — значение по умолчанию.
        const pending = stateRef.current.clarifications.filter((c) => c.answered === undefined)
        if (pending.length > 0) {
          note(5, 'Если чего-то не хватает, система спрашивает, но не настаивает. Пропускаем — возьмём значение по умолчанию.')
          if (!(await pause(3500))) return
          for (const q of pending) {
            dispatch({ type: 'CLARIFY_DISMISS', id: q.id })
            if (!(await pause(2000))) return
          }
        }

        note(6, 'Запускаем поиск. Это второе нажатие на стрелку у текстового поля или долгое нажатие на микрофон.')
        if (!(await pause(3500))) return
        dispatch({ type: 'APPLY_DEFAULTS' })
        dispatch({ type: 'SEARCH_START', at: Date.now(), refresh: false })
        setDemoNote(null)

        // Второй экран: ждём выдачу, дальше те же подписи. Любое действие пользователя обрывает демо.
        let stopped = false
        const stop = (e: Event) => {
          if (e.isTrusted) stopped = true
        }
        window.addEventListener('pointerdown', stop, true)
        window.addEventListener('keydown', stop, true)
        try {
          const here = () => !stopped && gen === resetGen.current && stateRef.current.phase === 'results'
          const wait = async (ms: number) => {
            await new Promise((r) => window.setTimeout(r, ms))
            return here()
          }
          for (let i = 0; i < 600 && !here(); i++) {
            if (stopped || gen !== resetGen.current || stateRef.current.phase === 'empty') return
            await new Promise((r) => window.setTimeout(r, 100))
          }
          if (!here()) return
          const click = (selector: string) => document.querySelector<HTMLElement>(selector)?.click()
          const EVIDENCE_ROW = '[aria-label="Почему подходит"] button'

          note(7, 'На втором экране в подборке «СО!звездие» Система показала лучшие отели под Ваши критерии. Цена и даты здесь демонстрационные. Все отели — из Берлина, из круга в 1 км вокруг Hackescher Markt.', 'card')
          if (!(await wait(6000))) return

          note(8, 'Под каждым отелем - объясняем, почему он подходит. Кружок показывает, насколько мы уверены: полный — факт, половина — вывод, пустой - нет данных.\nЦвет = вердикт: зелёный - подходит, оранжевый - компромисс или конфликт источников, серый - не подтверждено, нет данных или слабое значение без вердикта.', 'evidence')
          if (!(await wait(7500))) return
          note(8, 'Нажмём на строку: видно, откуда мы это знаем — источник, метод, дата и уверенность.', 'evidence')
          click(EVIDENCE_ROW)
          if (!(await wait(8000))) return
          click(EVIDENCE_ROW)
          if (!(await wait(800))) return

          note(9, 'Ниже — «Компромисс»: чем придётся пожертвовать. Мы не скрываем слабые места отеля.', 'tradeoff')
          if (!(await wait(6000))) return

          const pick = named()[2] ?? named()[1]
          if (pick) {
            note(10, 'Условия можно поменять прямо здесь, без нового поиска. Сделаем ещё одну плашку «обязательно» и нажмем «Обновить подборку».', 'panel')
            if (!(await wait(4500))) return
            if (!(await tapImportance(pick, 'must', wait))) return
            if (!(await wait(2500))) return
            note(10, 'Подборка обновилась под новое условие. Если число отелей снизилось, это эффект «обязательно». И наоборот, часто Вы можете увеличить подборку, сделав один из критериев желательным.', 'panel')
            if (!(await wait(6000))) return
          }

          note(11, 'Нажмите на «подробнее», чтобы получить полный разбор источников и оценки выбранных Вами критериев.')
          if (!(await wait(4500))) return
          click('[data-demo="details"]')
          if (!(await wait(9000))) return
          document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
          if (!(await wait(1000))) return

          note(12, 'Это все. Теперь попробуйте сами: диктуйте голосом или пишите. Настраивайте критерии по важности. Узнавайте о том, как оценивался отель по вашим критериям в «Подробнее».')
          await wait(7000)
        } finally {
          window.removeEventListener('pointerdown', stop, true)
          window.removeEventListener('keydown', stop, true)
        }
      } finally {
        setDemoNote(null)
        setDemoActive(false)
      }
    }

    /** Главный путь: одна фраза → подборка; правка плашек — после выдачи, как запасной путь. */
    const runOneStep = async () => {
      try {
        for (let i = 0; i < 300 && stateRef.current.phase !== 'clarifying'; i++) {
          if (!(await pause(100))) return
        }
        await chain.current
        if (!(await pause(800))) return
        // Сразу поиск, без экрана плашек и уточнений: как долгое нажатие на микрофон.
        const startedAt = Date.now()
        dispatch({ type: 'APPLY_DEFAULTS' })
        dispatch({ type: 'SEARCH_START', at: startedAt, refresh: false })
        setDemoNote(null)

        let stopped = false
        const stop = (e: Event) => {
          if (e.isTrusted) stopped = true
        }
        window.addEventListener('pointerdown', stop, true)
        window.addEventListener('keydown', stop, true)
        try {
          const here = () => !stopped && gen === resetGen.current && stateRef.current.phase === 'results'
          const wait = async (ms: number) => {
            await new Promise((r) => window.setTimeout(r, ms))
            return here()
          }
          for (let i = 0; i < 600 && !here(); i++) {
            if (stopped || gen !== resetGen.current || stateRef.current.phase === 'empty') return
            await new Promise((r) => window.setTimeout(r, 100))
          }
          if (!here()) return
          const click = (selector: string) => document.querySelector<HTMLElement>(selector)?.click()
          const EVIDENCE_ROW = '[aria-label="Почему подходит"] button'
          const main = (step: number, text: string, focus?: DemoFocus) => note(step, text, focus, 'main')
          const fix = (step: number, text: string, focus?: DemoFocus) => note(step, text, focus, 'fix')

          main(2, `Подборка готова — одна фраза, и всё. В «СО!звездие» — лучшие отели под Ваши критерии. Даты и гостей система подставила сама, их можно поменять.`, 'card')
          if (!(await wait(6500))) return
          main(3, 'Цена и даты здесь демонстрационные. Все отели — из Берлина, из круга в 1 км вокруг Hackescher Markt.', 'card')
          if (!(await wait(5000))) return

          main(4, 'Под каждым отелем - объясняем, почему он подходит. Кружок показывает, насколько мы уверены: полный — факт, половина — вывод, пустой - нет данных.\nЦвет = вердикт: зелёный - подходит, оранжевый - компромисс или конфликт источников, серый - не подтверждено, нет данных или слабое значение без вердикта.', 'evidence')
          if (!(await wait(7500))) return
          // Строка «Тишина ночью»: значение посчитано по шумовой карте Берлина (геоданные), с источником, датой и уверенностью.
          const quietRow = () =>
            [...document.querySelectorAll<HTMLElement>(EVIDENCE_ROW)].find((b) => b.getAttribute('aria-label')?.includes('Тишина ночью')) ??
            document.querySelector<HTMLElement>(EVIDENCE_ROW)
          main(4, 'Нажмём на строку «Тишина ночью». Её система посчитала сама по геоданным — официальной шумовой карте Берлина. Видно источник, метод, дату и уверенность.', 'evidence')
          quietRow()?.click()
          if (!(await wait(9000))) return
          quietRow()?.click()
          if (!(await wait(800))) return

          main(5, 'Ниже — «Компромисс»: чем придётся пожертвовать. Мы не скрываем слабые места отеля.', 'tradeoff')
          if (!(await wait(6000))) return

          main(6, 'Нажмите на «подробнее», чтобы получить полный разбор источников и оценки выбранных Вами критериев.')
          if (!(await wait(4500))) return
          click('[data-demo="details"]')
          if (!(await wait(9000))) return
          document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
          if (!(await wait(1000))) return

          // Запасной путь: правка без нового поиска.
          fix(7, 'Система поняла не так? Это можно поправить, не начиная заново.', 'panel')
          if (!(await wait(4500))) return
          const pick = named()[0]
          if (pick) {
            fix(8, 'Нажмите на плашку, если нужно скорректировать значение. Сделаем плашку «обязательно» и нажмем «Обновить подборку».', 'panel')
            if (!(await wait(3000))) return
            if (!(await tapImportance(pick, 'must', wait))) return
            const refresh = [...document.querySelectorAll<HTMLElement>('button')].find((b) => b.textContent?.trim() === 'Обновить подборку')
            refresh?.click()
            if (!(await wait(2500))) return
            fix(8, 'Подборка обновилась под новое условие. Если число отелей снизилось, это эффект «обязательно». И наоборот, часто Вы можете увеличить подборку, сделав один из критериев желательным.', 'panel')
            if (!(await wait(6500))) return
          }
          fix(9, 'Поправку можно и сказать: нажмите на глобус в «Мой запрос» и скажите, что поменять.', 'panel')
          if (!(await wait(5000))) return

          // В конце, для жюри — откуда система это знает: отель с настоящим конфликтом источников и диалогом с отельером.
          const conflict = await api
            .search({ text: 'тихо', persona: 'solo' })
            .then((r) => [...r.confirmed, ...r.not_confirmed].find((h) => h.hotel_id === DEMO_CONFLICT_HOTEL))
            .catch(() => undefined)
          if (!here()) return
          if (conflict) {
            // Подсвечивает блок отчёта в окне «подробнее», когда он загрузится, и прокручивает к нему.
            const show = async (selector: string) => {
              document.querySelector('[data-demo-tap]')?.removeAttribute('data-demo-tap')
              for (let i = 0; i < 50; i++) {
                const el = document.querySelector<HTMLElement>(selector)
                if (el) {
                  el.setAttribute('data-demo-tap', '')
                  el.scrollIntoView({ block: 'center', behavior: 'smooth' })
                  return
                }
                if (!(await wait(100))) return
              }
            }
            const about = (text: string) => setDemoNote({ step: 9, text, part: 'how', hotel: conflict })
            about(`Как система собирает данные. Откроем отель, где источники разошлись: «${conflict.name}».`)
            if (!(await wait(3000))) return
            about('Тишину ночью агент взял из шумовой карты Берлина и проверил по OpenStreetMap. По двум сторонам здания оценки разошлись — значения не усредняем, а спрашиваем отельера.')
            await show('[data-report-key="quiet_night"]')
            if (!(await wait(10000))) return
            about('Вопрос агента отельеру и ответ свободным текстом: система раскладывает его по полям. Ответ имитирован — настоящих отельеров у нас нет. Конфликт источников настоящий, из открытых данных: постановочный запасной сценарий не понадобился.')
            await show('[data-report="hotelier"]')
            if (!(await wait(11000))) return
            document.querySelector('[data-demo-tap]')?.removeAttribute('data-demo-tap')
            setDemoNote(null)
            if (!(await wait(1000))) return
          }

          main(10, 'Главное — одна фраза. Плашки — чтобы поправить, если нужно. Теперь попробуйте сами: диктуйте голосом или пишите, а разбор по Вашим критериям — в «подробнее».')
          await wait(7000)
        } finally {
          window.removeEventListener('pointerdown', stop, true)
          window.removeEventListener('keydown', stop, true)
        }
      } finally {
        setDemoNote(null)
        setDemoActive(false)
      }
    }

    void (classic ? runClassic() : runOneStep())
  }, [listen, providers, interpretField])

  /* ---------- Анимация поиска ---------- */
  // Анимация — фон ожидания, а не источник задержки: шар не обязан делать полный оборот.
  // Как только результат готов, он доворачивает и садится на остров на ISLAND_HOLD_MS — в любом сценарии.

  // Reduced motion: шар не крутится, остров показывается сразу.
  useEffect(() => {
    if (reduced && state.phase === 'searching' && state.anim === 'gather') {
      dispatch({ type: 'ANIM', anim: 'spin', at: Date.now() })
    }
  }, [reduced, state.phase, state.anim])

  useEffect(() => {
    if (state.phase !== 'searching' || state.anim !== 'spin' || !state.pending) return
    dispatch({ type: 'ANIM', anim: 'settle', at: Date.now() })
  }, [state.phase, state.anim, state.pending])

  // Пропуск анимации: сразу к результатам, как только они готовы.
  useEffect(() => {
    if (state.phase === 'searching' && state.skip && state.pending) {
      dispatch({ type: 'SHOW_RESULTS', at: Date.now() })
    }
  }, [state.phase, state.skip, state.pending])

  const onAnimPhaseEnd = useCallback((p: AnimPhase) => {
    const cur = stateRef.current
    if (cur.phase !== 'searching' || cur.anim !== p) return
    if (p === 'gather') dispatch({ type: 'ANIM', anim: 'spin', at: Date.now() })
    if (p === 'settle') dispatch({ type: 'ANIM', anim: 'dock', at: Date.now() })
    if (p === 'dock') dispatch({ type: 'SHOW_RESULTS', at: Date.now() })
  }, [])

  // Клик, запустивший поиск, и случайные повторные клики в первые секунды не должны пропускать анимацию с островом.
  const searchStartedAt = useRef(0)
  useEffect(() => {
    searchStartedAt.current = Date.now()
  }, [state.searchId])

  const skipAnimation = useCallback(() => {
    if (stateRef.current.phase !== 'searching') return
    if (Date.now() - searchStartedAt.current < 2000) return
    track('search_skipped')
    dispatch({ type: 'SKIP' })
  }, [])

  useEffect(() => {
    if (state.phase !== 'searching') return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') skipAnimation()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [state.phase, skipAnimation])

  /* ---------- Оплата (демо) ---------- */

  useEffect(() => {
    const co = state.checkout
    if (!co || co.step !== 'verifying') return
    const ctrl = new AbortController()
    providers.checker
      .verify(co.hotelId, co.oldPrice, stateRef.current.checkoutCount, ctrl.signal)
      .then((check) => dispatch({ type: 'CHECKOUT_VERIFIED', check }))
      .catch(() => undefined)
    return () => ctrl.abort()
  }, [state.checkout?.step, state.checkout?.hotelId, state.checkout?.oldPrice, providers])

  /* ---------- Действия для UI ---------- */

  const actions = useMemo(
    () => ({
      startListening,
      stopListening,
      playDemo,
      typeText,
      launch,
      stopAndLaunch,
      loadMore,
      refresh: () => dispatch({ type: 'REFRESH' }),
      editSearch: () => dispatch({ type: 'EDIT_SEARCH' }),
      backToStart: () => dispatch({ type: 'BACK_TO_START' }),
      resumeClarify: () => dispatch({ type: 'RESUME_CLARIFY' }),
      restoreResults: () => dispatch({ type: 'RESTORE_RESULTS' }),
      cycleCriterion: (id: string) => {
        track('tag_edited', { action: 'cycle', id })
        dispatch({ type: 'CRITERION_CYCLE', id })
      },
      removeCriterion: (id: string) => {
        track('tag_edited', { action: 'remove', id })
        dispatch({ type: 'CRITERION_REMOVE', id })
      },
      setCriterion: (id: string, patch: Partial<Criterion>, silent = false) => {
        track('tag_edited', { action: 'set', id })
        dispatch({ type: 'CRITERION_SET', id, patch, silent })
      },
      addCriterion: (criterion: Criterion, silent = false) => {
        track('tag_edited', { action: 'add', id: criterion.id })
        dispatch({ type: 'CRITERION_ADD', criterion, silent })
      },
      answerClarify: (id: 'budget' | 'purpose' | 'family', value: number | string) => {
        track('clarify_answered', { id, value })
        dispatch({ type: 'CLARIFY_ANSWER', id, value })
      },
      dismissClarify: (id: 'budget' | 'purpose' | 'family') => {
        track('clarify_dismissed', { id })
        dispatch({ type: 'CLARIFY_DISMISS', id })
      },
      relax: (key: string, action: 'make_preferred' | 'remove') => {
        track('relax_applied', { key })
        dispatch({ type: 'RELAX', key, action })
      },
      setPersona: (persona: Persona) => dispatch({ type: 'SET_PERSONA', persona }),
      dismiss: (id: string) => {
        track('card_swiped_left', { id })
        dispatch({ type: 'DISMISS' })
      },
      undo: () => dispatch({ type: 'UNDO' }),
      goToHotel: (id: string) => {
        dispatch({ type: 'GOTO_HOTEL', id })
      },
      go: (delta: 1 | -1) => {
        track('collection_nav', { delta })
        dispatch({ type: 'NAV', delta })
      },
      favorite: (id: string) => {
        track('card_favorited', { id })
        dispatch({ type: 'FAVORITE', id })
      },
      trackOpened: (id: string) => track('card_opened', { id }),
      trackDatesShifted: (id: string, window: string) => track('dates_shifted', { id, window }),
      openCheckout: (hotelId: string, price: number) => {
        const s = stateRef.current
        track('checkout_started', { hotelId })
        track('time_to_decision', { ms: Date.now() - s.resultsShownAt })
        dispatch({ type: 'CHECKOUT_OPEN', hotelId, price })
      },
      confirmPrice: () => dispatch({ type: 'CHECKOUT_CONFIRM' }),
      closeCheckout: () => dispatch({ type: 'CHECKOUT_CLOSE' }),
      reset: () => {
        sentRef.current = ''
        shownRef.current = ''
        prefixRef.current = ''
        meaningful.current = false
        guestsHeard.current = null
        resetGen.current += 1
        cancelLive()
        dispatch({ type: 'RESET' })
      },
      setDictationPrefix: (t: string) => {
        prefixRef.current = t
      },
      retrySearch: () => dispatch({ type: 'SEARCH_START', at: Date.now(), refresh: false }),
      skipAnimation,
      onAnimPhaseEnd,
    }),
    [startListening, stopListening, playDemo, typeText, launch, stopAndLaunch, loadMore, skipAnimation, onAnimPhaseEnd],
  )

  return { state, actions, reduced, speechSupported, demoNote, demoActive }
}
