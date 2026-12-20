import { ConciergeStage } from '../components/Shell/ConciergeStage'
import { EmptyState } from '../components/SearchResults/EmptyState'
import { initialState, type ConciergeState } from '../state/searchMachine'
import type { ErrorKind } from '../domain/types'
import type { useConcierge } from '../state/useConcierge'
import styles from './StatesGallery.module.css'

type Actions = ReturnType<typeof useConcierge>['actions']
const noop = () => undefined
// Заглушка действий: галерея только показывает состояния, ничего не запускает.
const actions = new Proxy({}, { get: () => noop }) as unknown as Actions

const KINDS: ErrorKind[] = ['speech_denied', 'speech_unsupported', 'speech_empty', 'search_failed']

/** ?states — все нештатные состояния на одном экране (для ревью и скриншотов). */
export default function StatesGallery() {
  return (
    <main className={styles.page}>
      <h1>Состояния прототипа</h1>
      <p>Нештатные сценарии: ошибки голоса и поиска, пустая выдача.</p>
      {KINDS.map((k) => {
        const s: ConciergeState = { ...initialState, phase: 'error', error: k }
        return (
          <section key={k} className={styles.night} data-theme="night" aria-label={`Ошибка: ${k}`}>
            <h2>Ошибка · {k}</h2>
            <ConciergeStage state={s} actions={actions} reduced speechSupported={k !== 'speech_unsupported'} />
          </section>
        )
      })}
      <section className={styles.day} data-theme="day">
        <h2>Пусто · смягчение условий</h2>
        <EmptyState
          relaxations={[
            { key: 'soundproofing', label: 'Сделать «Шумоизоляция окон» желательным, а не обязательным', action: 'make_preferred', found: 14, few: false },
            { key: 'budget', label: 'Сделать бюджет желательным, а не обязательным', action: 'make_preferred', found: 2, few: true },
          ]}
          onRelax={noop}
          onNew={noop}
        />
      </section>
    </main>
  )
}
