import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent as ReactKeyboardEvent } from 'react'
import * as Popover from '@radix-ui/react-popover'
import { MicButton } from '../MicButton/MicButton'
import { useMediaQuery } from '../../state/useMediaQuery'
import styles from './VoiceSearch.module.css'

interface Props {
  listening: boolean
  transcript: string
  speechSupported: boolean
  /** Распознавание не сработало: уже сказанное остаётся в поле, фокус уходит в поле. */
  speechFailed: boolean
  disabled?: boolean
  /** Демо ведёт пользователя сам: подсказку про микрофон скрываем. */
  hideHint?: boolean
  /** Пример запроса для окна подсказки на телефоне. */
  example?: string
  /** Текст, с которого поле начинает (например, при возврате к правке запроса). */
  initialText?: string
  onStart: () => void
  onStop: () => void
  /** Стрелка/Enter: показать плашки, затем искать; direct (долгое нажатие на микрофон) — искать сразу. */
  onLaunch: (text: string, direct?: boolean) => void
  /** Долгое нажатие во время записи: остановить запись и сразу искать. */
  onStopAndLaunch: () => void
  /** Текст поля, который диктовка дополняет. */
  onDictationPrefix: (text: string) => void
  /** Пользователь печатает: плашки появляются по ходу ввода, как при речи. */
  onType: (text: string) => void
  onPlayDemo: () => void
}

const DRAFT_KEY = 'sozvezdie.draft'

/** Подсказки в пустом поле: по одной на каждую из 8 характеристик MVP. */
const HINTS = [
  'тихо ночью',
  'хорошая шумоизоляция окон',
  'номер во двор, не на улицу',
  'кафе и магазины рядом, открытые допоздна',
  'рядом парк или сквер',
  'метро и транспорт ходят ночью',
  'рядом детская площадка и аптека',
  'рядом офисы и коворкинг',
]
const HINT_MS = 3000

/** Черновик живёт только в браузере (localStorage) до отправки; на сервер не уходит. */
function readDraft(): string {
  try {
    return window.localStorage.getItem(DRAFT_KEY) ?? ''
  } catch {
    return ''
  }
}
export function clearDraft() {
  writeDraft('')
}
function writeDraft(value: string) {
  try {
    if (value) window.localStorage.setItem(DRAFT_KEY, value)
    else window.localStorage.removeItem(DRAFT_KEY)
  } catch {
    /* localStorage недоступен — черновик просто не сохраняется */
  }
}

/** Голосовой консьерж: кнопка голоса по центру, текстовый ввод — запасной путь, пример — гарантия демо. */
export function VoiceSearch({ listening, transcript, speechSupported, speechFailed, disabled, hideHint, example, initialText = '', onStart, onStop, onLaunch, onStopAndLaunch, onDictationPrefix, onType, onPlayDemo }: Props) {
  // text — то, что в поле вне диктовки; base — набранное руками до и во время диктовки.
  const [text, setText] = useState(() => readDraft() || initialText)
  const [base, setBase] = useState('')
  const join = (a: string, b: string) => (a && b ? `${a.trimEnd()} ${b}` : a || b)
  const shown = listening ? join(base, transcript) : text
  const handlers = useRef({ listening, onStart, onStop, disabled })
  handlers.current = { listening, onStart, onStop, disabled }
  const inputRef = useRef<HTMLTextAreaElement>(null)
  // Пользователь печатал во время записи: набранный текст в приоритете над расшифровкой.
  const keepTyped = useRef(false)
  // Текст в поле надиктован и ещё не правился руками: показываем его серым.
  const [fromVoice, setFromVoice] = useState(false)
  const grey = listening || fromVoice
  // Подсказка в пустом поле меняется сама; при уменьшении движения остаётся первой.
  const [hintIdx, setHintIdx] = useState(0)
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const t = window.setInterval(() => setHintIdx((i) => (i + 1) % HINTS.length), HINT_MS)
    return () => window.clearInterval(t)
  }, [])

  useEffect(() => writeDraft(text), [text])

  // Пробел переключает запись, если фокус не в поле и не на кнопке.
  useEffect(() => {
    const typing = (t: EventTarget | null) =>
      t instanceof HTMLElement && (['INPUT', 'TEXTAREA', 'BUTTON', 'A'].includes(t.tagName) || t.isContentEditable || t.closest('[role="dialog"]') !== null)
    const down = (e: KeyboardEvent) => {
      if (e.code !== 'Space' || e.repeat || typing(e.target) || handlers.current.disabled) return
      e.preventDefault()
      if (handlers.current.listening) handlers.current.onStop()
      else handlers.current.onStart()
    }
    window.addEventListener('keydown', down)
    return () => window.removeEventListener('keydown', down)
  }, [])

  // Диктовка началась: фиксируем то, что уже набрано. Закончилась: в поле остаётся всё сказанное.
  const wasListening = useRef(false)
  useEffect(() => {
    if (listening && !wasListening.current) {
      keepTyped.current = false
      setBase(text)
      onDictationPrefix(text)
    }
    if (!listening && wasListening.current && transcript && !keepTyped.current) {
      setText(transcript)
      setFromVoice(true)
    }
    wasListening.current = listening
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [listening])
  useEffect(() => {
    if (!listening && transcript && !keepTyped.current) {
      setText(transcript)
      setFromVoice(true)
    }
  }, [listening, transcript])

  // Сбой распознавания: фокус в поле, пользователь продолжает печатать.
  useEffect(() => {
    if (speechFailed) inputRef.current?.focus()
  }, [speechFailed])

  const onChange = (value: string) => {
    setFromVoice(false)
    if (!listening) {
      setText(value)
      onType(value)
      return
    }
    // Печать во время записи останавливает запись; всё, что в поле, остаётся.
    keepTyped.current = true
    setText(value)
    onDictationPrefix(value)
    onType(value)
    handlers.current.onStop()
  }

  const launch = (e?: FormEvent, direct = false) => {
    e?.preventDefault()
    if (listening || shown.trim() === '') return
    writeDraft('')
    onLaunch(shown, direct)
  }

  const onKeyDown = (e: ReactKeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) launch(e)
  }

  // Долгое нажатие: во время записи — остановить и искать; в покое — искать по тексту поля (пустое поле — обычный клик).
  const onMicLong = () => {
    if (listening) {
      writeDraft('')
      onStopAndLaunch()
      return true
    }
    if (text.trim() === '') return false
    launch(undefined, true)
    return true
  }

  // На телефоне подсказка одна и та же и в покое, и во время записи.
  const mobile = useMediaQuery('(max-width: 600px)')
  const hint = mobile && speechSupported
    ? 'Нажмите и говорите. Длинное нажатие - начать поиск'
    : listening
    ? 'Говорите… нажмите, чтобы остановить · Длинное нажатие - начать поиск'
    : speechSupported
      ? 'Нажмите и говорите · Длинное нажатие - начать поиск'
      : 'Голосовой ввод недоступен в этом браузере (например, в Firefox) — напишите запрос или запустите демо'

  return (
    <section className={styles.root} aria-label="Голосовой поиск">
      {speechSupported && (
        <MicButton
          listening={listening}
          onToggle={listening ? onStop : onStart}
          onLongPress={onMicLong}
          label={listening ? 'Голосовой поиск: нажмите, чтобы остановить запись; удерживайте, чтобы сразу искать' : 'Голосовой поиск: нажмите и говорите; удерживайте, чтобы отправить запрос'}
          describedBy="ptt-hint"
          disabled={disabled}
        />
      )}
      <p id="ptt-hint" className={styles.hint}>
        {hideHint ? '' : hint}
      </p>
      {mobile && !hideHint && (
        <Popover.Root>
          <Popover.Trigger asChild>
            <button type="button" className={styles.help} aria-label="Подсказка">i</button>
          </Popover.Trigger>
          <Popover.Portal>
            <Popover.Content className={styles.helpPop} sideOffset={6} collisionPadding={12}>
              {hint}
              {example && <><br />Скажите или напишите, например: «{example}»</>}
              <Popover.Arrow className={styles.helpArrow} />
            </Popover.Content>
          </Popover.Portal>
        </Popover.Root>
      )}
      <form className={styles.form} onSubmit={launch}>
        <textarea
          ref={inputRef}
          className={`${styles.input} ${grey ? styles.voiceText : ''}`}
          value={shown}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={onKeyDown}
          onFocus={() => {
            // Нажали в поле во время записи: запись останавливается, шар возвращается в покой, стрелка снова активна.
            if (listening) onStop()
          }}
          rows={3}
          placeholder={`Например: ${HINTS[hintIdx]}`}
          aria-label="Запрос: надиктованный и набранный текст"
          enterKeyHint="send"
          autoComplete="off"
          disabled={disabled}
        />
        <button
          type="submit"
          className={`${styles.send} ${listening ? styles.sendPale : ''}`}
          aria-label="Запустить поиск"
          disabled={disabled || listening || shown.trim() === ''}
        >
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
            <path d="M5 12h14M13 6l6 6-6 6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </form>
      <button type="button" className={styles.demo} onClick={onPlayDemo} disabled={disabled}>
        Запустить демо
      </button>
    </section>
  )
}
