import { useEffect } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import type { DateWindow, RankedHotel } from '../../domain/types'
import { deckTitle } from '../../api/mapping'
import type { Criterion } from '../../domain/types'
import type { DemoNote } from '../../state/useConcierge'
import { HotelCard } from '../HotelCard/HotelCard'
import styles from './SearchResults.module.css'

interface Props {
  deckIds: string[]
  cursor: number
  hotels: RankedHotel[]
  /** Сколько отелей прошло отбор всего. */
  found: number
  loadingMore: boolean
  windows: DateWindow[]
  favorites: string[]
  refreshing: boolean
  criteria: Criterion[]
  reduced: boolean
  onMore: () => void
  onDismiss: (id: string) => void
  onNav: (delta: 1 | -1) => void
  onFavorite: (id: string) => void
  onDetails: (h: RankedHotel) => void
  onPay: (h: RankedHotel, price: number) => void
  onShift: (id: string, w: string) => void
  onFavorites: () => void
  onCompare: () => void
  favoritesCount: number
  demoNote?: DemoNote | null
}

/** Колода: свайп влево — следующий, стрелки дублируют жест; */
export function CardStack({ deckIds, cursor, hotels, found, loadingMore, windows, favorites, refreshing, criteria, reduced, onMore, onNav, onFavorite, onDetails, onPay, onShift, onFavorites, onCompare, favoritesCount, demoNote }: Props) {
  const id = deckIds[cursor]
  const done = cursor >= deckIds.length

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target
      if (t instanceof HTMLElement && (t.tagName === 'INPUT' || t.closest('[role="dialog"]'))) return
      if (e.key === 'ArrowLeft') onNav(-1)
      if (e.key === 'ArrowRight' && id) onNav(1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [id, onNav])

  const hotel = hotels.find((r) => r.hotel_id === id)
  const total = deckIds.length
  const hasMore = found > hotels.length

  return (
    <div className={`${styles.stage} ${refreshing ? styles.refreshing : ''}`}>
      <h2 className={styles.deckTitle}>СО!звездие</h2>
      <p className={styles.deckSub}>{deckTitle(found)}</p>
      <AnimatePresence mode="wait" initial={false}>
        {done || !hotel ? (
          <motion.div key="end" className={styles.end} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.2 }}>
            <button type="button" className={styles.endBack} onClick={() => onNav(-1)} aria-label="Вернуться к предыдущему отелю">
              <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </button>
            <h3>{hasMore ? 'Вы просмотрели лучшие варианты по Вашему запросу' : 'Это все варианты по Вашему запросу'}</h3>
            {hasMore && (
              <button type="button" className={styles.endLime} disabled={loadingMore} onClick={onMore}>
                {loadingMore ? 'Загружаю…' : 'Другие отели по моему запросу'}
              </button>
            )}
            <button type="button" className={styles.endOutline} onClick={onFavorites}>Мои фавориты</button>
            <button type="button" className={styles.endOutline} onClick={onCompare}>Сравнить{favoritesCount > 0 ? ` (${favoritesCount})` : ''}</button>
          </motion.div>
        ) : (
          <motion.div
            key={id}
            className={styles.drag}
            initial={{ opacity: 0, y: reduced ? 0 : 12 }}
            animate={{ opacity: 1, y: 0, x: 0 }}
            exit={{ opacity: 0, x: reduced ? 0 : -80 }}
            transition={{ duration: 0.22 }}
            drag={reduced ? false : 'x'}
            dragDirectionLock
            dragConstraints={{ left: 0, right: 0 }}
            dragElastic={0.3}
            onDragEnd={(_, info) => {
              if (info.offset.x < -100 || info.velocity.x < -500) onNav(1)
              else if ((info.offset.x > 100 || info.velocity.x > 500) && cursor > 0) onNav(-1)
            }}
          >
            <HotelCard
              hotel={hotel}
              criteria={criteria}
              index={cursor}
              windows={windows}
              favorite={favorites.includes(id)}
              onFavorite={() => onFavorite(id)}
              onDetails={() => onDetails(hotel)}
              onPay={(p) => onPay(hotel, p)}
              onShift={(w) => onShift(id, w)}
              onNav={onNav}
              canPrev={cursor > 0}
              position={`${cursor + 1} / ${total}`}
              demoNote={demoNote}
            />
          </motion.div>
        )}
      </AnimatePresence>
      {!done && <p className={styles.hint}>Стрелки на фото, ← → или свайп — листать подборку.</p>}
    </div>
  )
}
