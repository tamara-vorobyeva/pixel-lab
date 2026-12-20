import type { ApiCriterion, Column, PersonaId } from '../../api/types'
import type { DateWindow, RankedHotel } from '../../domain/types'
import { deckTitle, namedKeys } from '../../api/mapping'
import type { Criterion } from '../../domain/types'
import { useExplanations } from '../../api/useExplanations'
import { ColumnsTable, type ColumnsEntry } from './ColumnsTable'
import styles from './SearchResults.module.css'

/** Сколько отелей в одной «подборке»: первая страница выдачи (R-56). */
const PAGE = 5

interface Props {
  hotels: RankedHotel[]
  favorites: RankedHotel[]
  found: number
  loadingMore: boolean
  windows: DateWindow[]
  persona: PersonaId
  criteria: ApiCriterion[]
  allCriteria: Criterion[]
  favoriteIds: string[]
  onMore: () => void
  onCompare: () => void
  onFavorite: (id: string) => void
  onDetails: (h: RankedHotel) => void
  onPay: (h: RankedHotel, price: number) => void
}

/** Десктоп (R-57): «Созвездие» и избранное колонками; строки выровнены по `Explanation.columns`. */
export function ColumnsView({ hotels, favorites, found, loadingMore, windows, persona, criteria, allCriteria, favoriteIds, onMore, onCompare, onFavorite, onDetails, onPay }: Props) {
  const split = (list: RankedHotel[]) => {
    const out: RankedHotel[][] = []
    for (let i = 0; i < list.length; i += PAGE) out.push(list.slice(i, i + PAGE))
    return out
  }
  // «Созвездие» — ровно первая страница выдачи; «Другие» — только остальные, пересечения быть не может.
  const top = hotels.slice(0, PAGE)
  const topIds = new Set(top.map((h) => h.hotel_id))
  const rest = hotels.filter((h) => !topIds.has(h.hotel_id))
  const topConfirmed = top.filter((h) => h.confirmed)
  const chunks = [...(topConfirmed.length > 0 ? [topConfirmed] : []), ...split(rest.filter((h) => h.confirmed))]
  const otherFrom = topConfirmed.length > 0 ? 1 : 0
  const hasMore = found > hotels.length
  const keys = namedKeys(allCriteria)
  const pick = (cols: Column[]) => (keys ? cols.filter((c) => keys.has(c.key)) : cols)
  const common = { windows, onFavorite, onDetails, onPay }
  return (
    <div className={styles.stage}>
      <h2 className={styles.deckTitle}>СО!звездие</h2>
      <p className={styles.deckSub}>{deckTitle(found)}</p>
      {chunks.map((chunk, i) => (
        <section key={i} className={styles.colSection}>
          {i >= otherFrom && <h3 className={styles.colTitle}>Другие отели по моему запросу</h3>}
          <ColumnsTable
            caption={i < otherFrom ? 'Топ-5 отелей: таблица' : 'Другие отели по моему запросу: таблица'}
            entries={chunk.map((h) => ({ hotel: h, columns: pick(h.explanation.columns), coverage: h.explanation.coverage }))}
            favorites={favoriteIds}
            {...common}
          />
        </section>
      ))}
      {hasMore && (
        <button type="button" className={styles.moreCenter} disabled={loadingMore} onClick={onMore}>
          {loadingMore ? 'Загружаю…' : 'Другие отели по моему запросу'}
        </button>
      )}
      {favorites.length >= 2 && <button type="button" className={styles.moreCenter} onClick={onCompare}>Сравнить ({favorites.length})</button>}
      {favorites.length > 0 && <FavoritesColumns pick={pick} hotels={favorites} favoriteIds={favoriteIds} persona={persona} criteria={criteria} {...common} />}
    </div>
  )
}

function FavoritesColumns({ hotels, favoriteIds, persona, criteria, pick, ...rest }: { pick: (c: Column[]) => Column[] } & Pick<Props, 'persona' | 'criteria' | 'windows' | 'favoriteIds' | 'onFavorite' | 'onDetails' | 'onPay'> & { hotels: RankedHotel[] }) {
  const state = useExplanations(hotels.map((h) => h.hotel_id), persona, criteria)
  return (
    <section className={styles.colSection} aria-labelledby="fav-cols">
      <h3 id="fav-cols" className={styles.colTitle}>Избранное</h3>
      {state.status === 'loading' && <p role="status" className={styles.dialogNote}>Собираю избранное…</p>}
      {state.status === 'error' && <p role="alert" className={styles.dialogNote}>Не удалось загрузить избранное. Попробуйте ещё раз.</p>}
      {state.status === 'ok' && (
        <ColumnsTable
          caption="Избранное: таблица"
          entries={hotels.flatMap((h): ColumnsEntry[] => {
            const e = state.byId[h.hotel_id]
            return e ? [{ hotel: h, columns: pick(e.columns), coverage: e.coverage }] : []
          })}
          favorites={favoriteIds}
          {...rest}
        />
      )}
    </section>
  )
}
