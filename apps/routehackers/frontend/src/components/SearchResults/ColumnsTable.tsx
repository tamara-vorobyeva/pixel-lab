import type { Column, Coverage } from '../../api/types'
import type { DateWindow, RankedHotel } from '../../domain/types'
import { midPrice, quietLabel, typeName, valueText } from '../../api/mapping'
import { demoAvailability } from '../../services/demoAvailability'
import { formatRub } from '../../services/dates'
import { HeartIcon } from '../Icons/ActionIcons'
import { markerChar } from '../HotelCard/EvidenceRow'
import styles from './ColumnsTable.module.css'

export interface ColumnsEntry {
  hotel: RankedHotel
  columns: Column[]
  coverage: Coverage
}

interface Props {
  caption: string
  entries: ColumnsEntry[]
  windows: DateWindow[]
  favorites: string[]
  onFavorite: (id: string) => void
  onDetails: (h: RankedHotel) => void
  onPay: (h: RankedHotel, price: number) => void
}

const STATUS_SR: Record<Column['status'], string> = {
  confirmed: 'факт',
  inferred: 'вывод',
  unknown: 'данных нет',
  conflict: 'источники расходятся',
}

/**
 * Отели колонками, характеристики строками (R-57). Строки выровнены по ключу: у всех отелей одного запроса набор и порядок
 * совпадают, «неизвестно» тоже показано. «Лучший в строке» не отмечаем: API не отдаёт балл по строке (B-52).
 */
export function ColumnsTable({ caption, entries, windows, favorites, onFavorite, onDetails, onPay }: Props) {
  const rows = entries[0]?.columns ?? []
  return (
    <div className={styles.scroll}>
      <table className={styles.table}>
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            <td className={styles.corner} />
            {entries.map(({ hotel: h, coverage }) => (
              <th key={h.hotel_id} scope="col" className={styles.head}>
                <img className={styles.photo} src={`${import.meta.env.BASE_URL}hotels/room-placeholder.svg`} alt="" aria-hidden="true" />
                <span className={styles.name} title={h.name}>{h.name}</span>
                <span className={styles.sub}>{typeName(h.accommodation_type)}</span>
                {coverage.total > 0 && (
                  <span className={styles.sub}>
                    Подходит по {coverage.matched} из {coverage.total}
                    {coverage.unconfirmed > 0 ? `, не подтверждено ${coverage.unconfirmed}` : ''}
                  </span>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.key}>
              <th scope="row" className={styles.rowHead}>{row.title}</th>
              {entries.map(({ hotel: h, columns }) => {
                const c = columns.find((x) => x.key === row.key)
                if (!c) return <td key={h.hotel_id} className={styles.cell}><span aria-hidden="true">○</span> неизвестно</td>
                return (
                  <td key={h.hotel_id} className={styles.cell}>
                    <span aria-hidden="true">{markerChar(c.status)}</span>
                    <span className="sr-only">{STATUS_SR[c.status]}: </span>{' '}
                    {c.status === 'unknown' ? 'неизвестно' : (quietLabel(c) ?? valueText(c.value_text))}
                    {c.scope && <span className={styles.sub}>{c.scope}</span>}
                    {c.confidence_word && <span className={styles.sub}>уверенность: {c.confidence_word}</span>}
                  </td>
                )
              })}
            </tr>
          ))}
          <tr>
            <th scope="row" className={styles.rowHead}>Цена за ночь</th>
            {entries.map(({ hotel: h }) => {
              const mid = midPrice(h)
              return (
                <td key={h.hotel_id} className={`${styles.cell} num`}>
                  {mid === null ? 'цена неизвестна' : formatRub(mid)}
                  <span className={styles.sub}>Демо-данные</span>
                </td>
              )
            })}
          </tr>
          <tr>
            <td />
            {entries.map(({ hotel: h }) => {
              const mid = midPrice(h)
              const av = demoAvailability(h.hotel_id, windows)[windows[0].id]
              const price = mid === null ? null : Math.round((mid * (av?.discountPct ? 1 - av.discountPct / 100 : 1)) / 100) * 100
              const fav = favorites.includes(h.hotel_id)
              return (
                <td key={h.hotel_id} className={styles.actions}>
                  <button type="button" className={styles.link} data-demo="details" onClick={() => onDetails(h)}>подробнее</button>
                  <div className={styles.btns}>
                    <button type="button" className={styles.pay} disabled={!av?.free || price === null} onClick={() => price !== null && onPay(h, price)}>
                      Забронировать
                    </button>
                    <button type="button" className={styles.fav} aria-pressed={fav} title="Сохранить" aria-label={fav ? `Убрать из избранного: ${h.name}` : `В избранное: ${h.name}`} onClick={() => onFavorite(h.hotel_id)}>
                      <HeartIcon filled={fav} size={30} />
                    </button>
                  </div>
                </td>
              )
            })}
          </tr>
        </tbody>
      </table>
    </div>
  )
}
