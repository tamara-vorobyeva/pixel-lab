import type { Relaxation } from '../../domain/types'
import styles from './SearchResults.module.css'

interface Props {
  relaxations: Relaxation[]
  onRelax: (r: Relaxation) => void
  onNew: () => void
}

/** Пустая выдача: конкретные способы смягчить запрос и сколько вариантов они дадут (R-55). */
export function EmptyState({ relaxations, onRelax, onNew }: Props) {
  return (
    <section className={styles.empty} aria-labelledby="empty-title">
      <h2 id="empty-title" className={styles.emptyTitle}>Под все условия сразу ничего не нашлось</h2>
      {relaxations.length > 0 && (
        <div className={styles.relax}>
          <p>Что можно смягчить:</p>
          {relaxations.map((r) => (
            <button key={r.key} type="button" className={`${styles.relaxBtn} ${r.few ? styles.relaxFew : ''}`} onClick={() => onRelax(r)}>
              {r.label} — найдётся {r.found}
              {r.few && <span className={styles.relaxMeta}>мало вариантов</span>}
            </button>
          ))}
        </div>
      )}
      <p className={styles.micNote}>Плашки запроса можно менять на месте — выдача пересчитается сразу.</p>
      <button type="button" className={styles.linkBtn} onClick={onNew}>Новый поиск (на стартовую страницу)</button>
    </section>
  )
}
