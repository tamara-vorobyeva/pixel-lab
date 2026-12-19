import { useEffect, useMemo, useRef, useState } from 'react'
import type { Criterion, DateWindow, RankedHotel } from '../../domain/types'
import { demoLabel, type DemoNote } from '../../state/useConcierge'
import { evidenceItems, midPrice, namedKeys, typeName } from '../../api/mapping'
import { demoAvailability } from '../../services/demoAvailability'
import { formatRub } from '../../services/dates'
import { DateShifter } from './DateShifter'
import { HeartIcon } from '../Icons/ActionIcons'
import { EvidenceRow } from './EvidenceRow'
import { PhotoPlaceholder } from './PhotoPlaceholder'
import styles from './HotelCard.module.css'

interface Props {
  hotel: RankedHotel
  /** Критерии запроса: на карточке показываем только названные пользователем. */
  criteria: Criterion[]
  index: number
  windows: DateWindow[]
  favorite: boolean
  onFavorite: () => void
  onDetails: () => void
  onPay: (price: number) => void
  onShift: (windowId: string) => void
  /** Стрелки подборки: -1 назад, +1 вперёд. */
  onNav: (delta: 1 | -1) => void
  canPrev: boolean
  position: string
  /** Подпись шага демо, если он про эту карточку. */
  demoNote?: DemoNote | null
}

/** Подпись шага демо прямо на карточке: шаги 8–9 про карточку, поэтому и объяснение рядом с нужным блоком. */
function DemoCaption({ note }: { note: DemoNote }) {
  const ref = useRef<HTMLParagraphElement>(null)
  useEffect(() => {
    ref.current?.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }, [note.step, note.focus])
  return (
    <p ref={ref} className={styles.demoCaption} data-part={note.part} role="status" aria-live="polite">
      <strong>{demoLabel(note)}</strong>
      {note.text}
    </p>
  )
}

/** Карточка-объяснение: почему этот отель, насколько мы уверены и на какой компромисс идём. */
export function HotelCard({ hotel: h, criteria, index, windows, favorite, onFavorite, onDetails, onPay, onShift, onNav, canPrev, position, demoNote }: Props) {
  const allItems = useMemo(() => evidenceItems(h), [h])
  // Связка с запросом: строки и компромиссы только по тому, что назвал пользователь; полный разбор — в «подробнее».
  const keys = useMemo(() => namedKeys(criteria), [criteria])
  const items = useMemo(() => (keys ? allItems.filter((i) => keys.has(i.column.key)) : allItems), [allItems, keys])
  const availability = useMemo(() => demoAvailability(h.hotel_id, windows), [h.hotel_id, windows])
  const [windowId, setWindowId] = useState(windows[0].id)
  const av = availability[windowId]
  const canPay = Boolean(av?.free)
  const mid = midPrice(h)
  const price = mid === null ? null : Math.round((mid * (av?.discountPct ? 1 - av.discountPct / 100 : 1)) / 100) * 100
  const { coverage } = h.explanation
  const unconfirmedTitles = items.filter((i) => i.verdict === 'unconfirmed').map((i) => i.column.title)
  // Слабые стороны — слабейшие характеристики; «дороже бюджета» показывается у цены, не здесь (R-67).
  const tradeoffs = h.explanation.tradeoffs
    .filter((t) => !keys || keys.has(t.key))
    .map((t) => `${items.find((i) => i.column.key === t.key)?.column.title ?? t.key}: слабая сторона`)
    .slice(0, 2)
  const overBy = h.over_budget && h.budget != null && h.price_from != null ? h.price_from - h.budget : null

  return (
    <article className={styles.card} aria-label={`Вариант: ${h.name}`}>
      <PhotoPlaceholder id={h.hotel_id} name={h.name} variant={index}>
        <span className={`${styles.counter} num`}>{position}</span>
      </PhotoPlaceholder>

      <div className={styles.head}>
        <div>
          <h3 className={styles.title}>{h.name}</h3>
          <p className={styles.sub}>{typeName(h.accommodation_type)} · Берлин, у Hackescher Markt</p>
        </div>
      </div>
      <p className={styles.demoNote}>Демо-данные: даты, цена, наличие, оплата</p>

      {coverage.total > 0 && (
        <p className={styles.fit}>
          Подходит по {coverage.matched} из {coverage.total}
          {coverage.unconfirmed > 0 ? `, ещё ${coverage.unconfirmed} не подтверждено` : ''}{' '}
        </p>
      )}
      <ul className={styles.evidence} aria-label="Почему подходит">
        {items.map((i) => (
          <EvidenceRow key={i.column.key} item={i} hotelId={h.hotel_id} />
        ))}
      </ul>

      {demoNote?.focus === 'evidence' && <DemoCaption note={demoNote} />}

      <div className={styles.midRow}>
        <button type="button" className={`${styles.arrow} ${styles.arrowPrev}`} aria-label="Предыдущий отель подборки" disabled={!canPrev} onClick={() => onNav(-1)}>
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </button>
        <button type="button" className={`${styles.arrow} ${styles.arrowNext}`} aria-label="Следующий отель подборки" onClick={() => onNav(1)}>
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M9 5l7 7-7 7" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
        </button>
        <div className={styles.detailsRow}>
          <button type="button" className={styles.link} data-demo="details" onClick={onDetails}>
            подробнее
          </button>
        </div>
        {!h.confirmed && (
          <p className={styles.noFit} role="status">
            <strong>Не подтверждено: {unconfirmedTitles.join(', ') || 'часть условий'}.</strong> Это не значит «не подходит»: данных пока нет. Нажмите на строку, чтобы увидеть вопрос к отелю.
          </p>
        )}
        {tradeoffs.length > 0 && (
          <p className={styles.tradeoff} data-demo-tradeoff>
            <strong>Компромисс: </strong>
            {tradeoffs.join('; ')}.
          </p>
        )}
        {tradeoffs.length === 0 && h.confirmed && coverage.unconfirmed === 0 && !h.over_budget && (
          <p className={`${styles.tradeoff} ${styles.tradeoffOk}`} data-demo-tradeoff>
            <strong>Компромисс: </strong>
            нет, всё из вашего запроса подходит.
          </p>
        )}
      </div>

      {demoNote?.focus === 'tradeoff' && <DemoCaption note={demoNote} />}

      <DateShifter windows={windows} availability={availability} initialId={windows[0].id} value={windowId} onChange={(id, auto) => {
        setWindowId(id)
        if (!auto) onShift(id)
      }} />

      <div className={styles.buy}>
        <p className={`${styles.priceBig} num`}>
          {price === null ? 'цена неизвестна' : formatRub(price)}
          {av?.discountPct ? <span className={styles.priceDiscount}> −{av.discountPct}%</span> : null}
        </p>
        <p className={styles.priceNote}>
          за 1 ночь · {h.price_known && h.price_from != null && h.price_to != null ? `диапазон ${formatRub(h.price_from)} – ${formatRub(h.price_to)} · ` : ''}Демо-данные
        </p>
        {overBy !== null && overBy > 0 && (
          <p className={styles.overBudget}>Дороже бюджета на {formatRub(overBy)} · Демо-данные</p>
        )}
        <p className={styles.taxes}>Все налоги включены</p>
        <div className={styles.actions}>
          <button type="button" className={styles.pay} disabled={!canPay || price === null} onClick={() => price !== null && onPay(price)}>
            Забронировать
          </button>
          <button type="button" className={`${styles.ghost} ${styles.fav} ${favorite ? styles.ghostOn : ''}`} aria-pressed={favorite} title="Сохранить" aria-label={favorite ? 'Убрать из избранного' : 'В избранное'} onClick={onFavorite}>
            <HeartIcon filled={favorite} size={30} />
          </button>
        </div>
      </div>
    </article>
  )
}
