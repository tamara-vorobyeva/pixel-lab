import { useState } from 'react'
import * as Popover from '@radix-ui/react-popover'
import type { EvidenceItem, EvidenceLevel, Verdict } from '../../domain/types'
import type { HotelQuestion } from '../../api/types'
import { useQuestions } from '../../api/useQuestions'
import { methodName, quietLabel, ruDate, valueText } from '../../api/mapping'
import styles from './HotelCard.module.css'

const LEVEL_SR: Record<EvidenceLevel, string> = {
  confirmed: 'Факт: расчёт по данным или ответ отеля',
  inferred: 'Вывод с невысокой уверенностью',
  unknown: 'Данных нет',
  conflict: 'Источники расходятся',
}

const MARKER_CHAR: Record<EvidenceLevel, string> = { confirmed: '●', inferred: '◐', unknown: '○', conflict: '⚠' }
export const markerChar = (l: EvidenceLevel) => MARKER_CHAR[l]

/**
 * Кружок-«пирог». Цвет — вердикт: зелёный подходит, оранжевый компромисс или конфликт, серый всё остальное
 * (не подтверждено, нет данных, без вердикта). Заливка — статус, как ●◐○: полный факт, половина вывод или конфликт, пустой нет данных.
 */
function pie(item: EvidenceItem): { p: number; c: string } {
  const { status } = item.column
  const p = status === 'confirmed' ? 100 : status === 'unknown' ? 0 : 50
  if (status === 'conflict' || item.verdict === 'tradeoff') return { p, c: 'var(--c-orange)' }
  return { p, c: item.verdict === 'match' ? 'var(--c-success-ink)' : 'var(--c-ink-2)' }
}

/** Тот же кружок, что в карточке отеля; используется и в окне сравнения. */
export function Pie({ item }: { item: EvidenceItem }) {
  const { p, c } = pie(item)
  return <span className={`${styles.marker} ${styles.pie}`} style={{ '--p': p, '--mc': c } as React.CSSProperties} aria-hidden="true" />
}

const VERDICT_TEXT: Record<Verdict, string> = {
  match: 'подходит',
  tradeoff: 'слабая сторона',
  unconfirmed: 'не подтверждено',
  none: '',
}

/** Состояние вопроса отельеру по характеристике: задан и ждёт ответа, отвечен, не задавался, ещё не знаем. */
type Asked = 'pending' | 'answered' | 'none' | null

function askedState(list: HotelQuestion[] | null, key: string): Asked {
  if (list === null) return null
  const mine = list.filter((q) => q.key === key)
  if (mine.length === 0) return 'none'
  return mine.some((q) => q.answer_text) ? 'answered' : 'pending'
}

export function rowText(item: EvidenceItem, asked: Asked = null): string {
  const { status, value_text } = item.column
  if (status === 'unknown') return asked === 'pending' ? 'нет данных · вопрос отельеру задан' : 'нет данных'
  if (status === 'conflict') return 'источники расходятся'
  // Фактическое число (метры, рейсы, места) показываем рядом с вердиктом; оценку 0–1 числом не показываем.
  const v = quietLabel(item.column) ?? valueText(value_text)
  const word = VERDICT_TEXT[item.verdict]
  if (!word) return v
  return /^[0-9]/.test(v) || quietLabel(item.column) ? `${word} · ${v}` : word
}

function rowLabel(item: EvidenceItem, asked: Asked): string {
  const { status, confidence_word } = item.column
  if (status === 'unknown') return asked === 'pending' ? 'ждём ответа' : asked === 'none' ? 'вопрос не задавался' : ''
  if (status === 'conflict') return 'два значения'
  return confidence_word ? `уверенность: ${confidence_word}` : ''
}

interface Props {
  item: EvidenceItem
  hotelId: string
  /** Источник раскрывается под строкой (для окна «Подробнее»), а не во всплывающем окне. */
  inline?: boolean
}

/** Строка разбора: форма маркера и подпись отличают факт (●), вывод (◐), «неизвестно» (○) и конфликт (⚠). */
export function EvidenceRow({ item, hotelId, inline = false }: Props) {
  const { column } = item
  const title = column.scope ? `${column.title} · ${column.scope}` : column.title
  // Пишем «вопрос задан» только если он правда есть в /questions: агент спросил не все отели.
  const asked = askedState(useQuestions(hotelId), column.key)
  const text = rowText(item, asked)
  const label = rowLabel(item, asked)
  const { p, c } = pie(item)
  const body = (
    <>
      <span className={`${styles.marker} ${styles.pie}`} style={{ '--p': p, '--mc': c } as React.CSSProperties} aria-hidden="true" />
      <span className={styles.rowMain}>
        <span className={styles.rowTitle}>{title}</span>
        <span className={styles.rowText}>{text}</span>
      </span>
      <span className={styles.rowLevel}>{label}</span>
    </>
  )
  const aria = `${LEVEL_SR[column.status]}: ${title}. ${text}. ${label}. Показать, откуда это известно`

  if (inline) return <InlineRow item={item} hotelId={hotelId} body={body} aria={aria} />

  return (
    <li className={styles.row}>
      <Popover.Root>
        <Popover.Trigger asChild>
          <button type="button" className={`${styles.rowInner} ${styles.rowButton}`} aria-label={aria}>
            {body}
          </button>
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Content className={styles.pop} sideOffset={6} collisionPadding={12}>
            <EvidenceDetails item={item} hotelId={hotelId} />
            <Popover.Arrow className={styles.popArrow} />
          </Popover.Content>
        </Popover.Portal>
      </Popover.Root>
    </li>
  )
}

/** Вопросы системы к (имитированному) отельеру по этой характеристике: вопрос, ответ, пометка «ответ имитирован» (R-53). */
function HotelierQA({ hotelId, keyName }: { hotelId: string; keyName: string }) {
  const all = useQuestions(hotelId)
  if (all === null) return <p className={styles.popSource}>Загружаю вопросы к отелю…</p>
  const list = all.filter((q) => q.key === keyName)
  if (list.length === 0) return <p className={styles.popSource}>Вопрос отелю по этой характеристике не задавался.</p>
  return (
    <ol className={styles.steps}>
      {list.map((q) => (
        <li key={q.asked_at + q.reason}>
          Спросили отель: «{q.question}»
          <br />
          {q.answer_text ? (
            <>Ответ: «{q.answer_text}» {q.simulated && <em className={styles.sim}>(ответ имитирован)</em>}</>
          ) : (
            <em className={styles.sim}>ответа пока нет</em>
          )}
        </li>
      ))}
    </ol>
  )
}

/** Откуда известно: источник, метод, дата, срок годности, уверенность словом и её причина. Числа уверенности не показываем (R-23). */
function EvidenceDetails({ item, hotelId }: { item: EvidenceItem; hotelId: string }) {
  const { column, line } = item
  const ref = column.ref[0]
  if (column.status === 'unknown') {
    return (
      <>
        <p className={styles.popQuote}>{column.title}: данных нет.</p>
        <p className={styles.popSource}>Открытого источника нет — значение не определено. Ниже — что агент спросил у отеля.</p>
        <HotelierQA hotelId={hotelId} keyName={column.key} />
      </>
    )
  }
  return (
    <>
      {column.status === 'conflict' && line && <p className={styles.popQuote}>{line.text}</p>}
      <dl className={styles.popList}>
        <dt>Значение</dt>
        <dd>{quietLabel(column) ?? valueText(column.value_text)}</dd>
        {column.scope && (
          <>
            <dt>Сторона</dt>
            <dd>{column.scope}. Другие номера могут отличаться</dd>
          </>
        )}
        <dt>Источник</dt>
        <dd>{column.source ?? '—'}</dd>
        {ref?.method && (
          <>
            <dt>Метод</dt>
            <dd>{methodName(ref.method)}</dd>
          </>
        )}
        {ref?.retrieved_at && (
          <>
            <dt>Получено</dt>
            <dd>{ruDate(ref.retrieved_at)}</dd>
          </>
        )}
        {ref?.valid_until && (
          <>
            <dt>Актуально до</dt>
            <dd>{ruDate(ref.valid_until)}</dd>
          </>
        )}
        {column.confidence_word && (
          <>
            <dt>Уверенность</dt>
            <dd>
              {column.confidence_word}
              {ref?.confidence_basis ? ` — ${ref.confidence_basis.charAt(0).toLowerCase()}${ref.confidence_basis.slice(1)}` : ''}
            </dd>
          </>
        )}
      </dl>
      {column.status === 'conflict' && <HotelierQA hotelId={hotelId} keyName={column.key} />}
    </>
  )
}

/** Внутри окна «Подробнее» источник раскрывается под строкой, а не во втором окне поверх первого. */
function InlineRow({ item, hotelId, body, aria }: { item: EvidenceItem; hotelId: string; body: React.ReactNode; aria: string }) {
  const [open, setOpen] = useState(false)
  return (
    <li className={styles.row}>
      <button type="button" className={`${styles.rowInner} ${styles.rowButton}`} aria-label={aria} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {body}
      </button>
      {open && (
        <div className={styles.inlineBody}>
          <EvidenceDetails item={item} hotelId={hotelId} />
        </div>
      )}
    </li>
  )
}
