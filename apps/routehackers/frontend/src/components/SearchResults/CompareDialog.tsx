import { useEffect, useMemo, useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import type { ApiCriterion, Column, Explanation, PersonaId } from '../../api/types'
import type { EvidenceItem, RankedHotel, Verdict } from '../../domain/types'
import { api } from '../../api/client'
import { evidenceFromExplanation, midPrice, typeName, valueText } from '../../api/mapping'
import { formatRub } from '../../services/dates'
import { Pie } from '../HotelCard/EvidenceRow'

const VERDICT_SR: Record<Verdict, string> = { match: 'подходит. ', tradeoff: 'компромисс. ', unconfirmed: 'не подтверждено. ', none: '' }
import styles from './SearchResults.module.css'

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Отели из избранного в порядке добавления; сравниваются последние три. */
  hotels: RankedHotel[]
  persona: PersonaId
  criteria: ApiCriterion[]
  /** «Перейти в карточку отеля»: закрывает окно и показывает карточку в подборке. */
  onGoToHotel: (h: RankedHotel) => void
}

const MAX_COMPARED = 3

/**
 * Сравнение избранного (2–3 отеля): строки выровнены по характеристикам запроса, неизвестное тоже показано.
 * Объяснение для каждого отеля берётся из /explain с текущими критериями, поэтому набор и порядок строк у всех одинаковый.
 * «Лучший в строке» не отмечаем: API не отдаёт нормированный балл по строке, угадывать по тексту значения нельзя (B-52).
 */
export function CompareDialog({ open, onOpenChange, hotels, persona, criteria, onGoToHotel }: Props) {
  const picked = hotels.slice(-MAX_COMPARED)
  const [data, setData] = useState<Record<string, Explanation>>({})
  const [failed, setFailed] = useState(false)
  const [onlyDiff, setOnlyDiff] = useState(false)
  const key = picked.map((h) => h.hotel_id).join('|') + JSON.stringify(criteria) + persona

  useEffect(() => {
    if (!open || picked.length < 2) return
    const ctrl = new AbortController()
    setFailed(false)
    Promise.all(picked.map((h) => api.explain(h.hotel_id, persona, criteria, ctrl.signal).then((e) => [h.hotel_id, e] as const)))
      .then((pairs) => setData(Object.fromEntries(pairs)))
      .catch((e: unknown) => {
        if (!(e instanceof DOMException && e.name === 'AbortError')) setFailed(true)
      })
    return () => ctrl.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, key])

  const ready = picked.length >= 2 && picked.every((h) => data[h.hotel_id])
  const rows = useMemo(() => {
    if (!ready) return []
    const base = data[picked[0].hotel_id].columns
    return base.map((col, i) => {
      const cells: Column[] = picked.map((h) => data[h.hotel_id].columns[i] ?? col)
      const items: EvidenceItem[] = picked.map((h, n) => evidenceFromExplanation(data[h.hotel_id])[i] ?? { column: cells[n], verdict: 'none', line: null })
      const differs = cells.some((c) => c.value_text !== cells[0].value_text || c.status !== cells[0].status)
      return { title: col.title, cells, items, differs }
    })
  }, [ready, data, picked])
  const shown = onlyDiff ? rows.filter((r) => r.differs) : rows

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className={styles.overlay} />
        <Dialog.Content className={`${styles.dialog} ${styles.compare}`}>
          <Dialog.Close className={styles.close} aria-label="Закрыть">✕</Dialog.Close>
          <Dialog.Title className="balance">Сравнение отелей</Dialog.Title>
          <Dialog.Description className={styles.dialogNote}>
            Сравниваются отели, добавленные в «Мои фавориты» (последние три). Более подробный отчет о метриках и источниках Вы найдете в карточке отеля. Цена — Демо-данные.
          </Dialog.Description>
          {picked.length < 2 ? (
            <p className={styles.dialogNote}>Отметьте сердечком минимум два отеля на карточках — и они появятся здесь рядом друг с другом.</p>
          ) : failed ? (
            <p role="alert" className={styles.dialogNote}>Не удалось загрузить сравнение. Попробуйте ещё раз.</p>
          ) : !ready ? (
            <p role="status" className={styles.dialogNote}>Собираю сравнение…</p>
          ) : (
            <>
              <label className={styles.compareToggle}>
                <input type="checkbox" checked={onlyDiff} onChange={(e) => setOnlyDiff(e.target.checked)} /> Показать только различия
              </label>
              <div className={styles.compareScroll}>
                <table className={styles.compareTable}>
                  <thead>
                    <tr>
                      <th scope="col"><span className="sr-only">Характеристика</span></th>
                      {picked.map((h) => (
                        <th key={h.hotel_id} scope="col">
                          <span className={styles.compareName}>{h.name}</span>
                          <button type="button" className={styles.cardLink} onClick={() => onGoToHotel(h)}>Перейти в карточку отеля</button>
                          <span className={styles.compareSub}>{typeName(h.accommodation_type)}</span>
                          <span className={`${styles.compareSub} num`}>{midPrice(h) === null ? 'цена неизвестна' : `${formatRub(midPrice(h) ?? 0)} за ночь (Демо-данные)`}</span>
                          <span className={styles.compareSub}>
                            Подходит по {data[h.hotel_id].coverage.matched} из {data[h.hotel_id].coverage.total}
                            {data[h.hotel_id].coverage.unconfirmed > 0 ? `, не подтверждено ${data[h.hotel_id].coverage.unconfirmed}` : ''}
                          </span>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((r) => (
                      <tr key={r.title}>
                        <th scope="row">{r.title}</th>
                        {r.cells.map((c, i) => (
                          <td key={picked[i].hotel_id}>
                            <span className={styles.compareMark}>
                              <Pie item={r.items[i]} />
                              <span className="sr-only">{VERDICT_SR[r.items[i].verdict] ?? ''}</span>
                            </span>
                            {c.status === 'unknown' ? 'неизвестно' : valueText(c.value_text)}
                            {c.scope && <span className={styles.compareSub}>{c.scope}</span>}
                            {c.confidence_word && <span className={styles.compareSub}>уверенность: {c.confidence_word}</span>}
                          </td>
                        ))}
                      </tr>
                    ))}
                    {shown.length === 0 && (
                      <tr><td colSpan={picked.length + 1}>Различий по этим характеристикам нет.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
