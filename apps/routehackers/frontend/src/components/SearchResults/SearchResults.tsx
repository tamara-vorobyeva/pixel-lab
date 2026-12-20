import { useEffect, useMemo, useRef, useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import type { RankedHotel } from '../../domain/types'
import { datesOf, evidenceItems, midPrice, toApi } from '../../api/mapping'
import { buildWindows, formatRub } from '../../services/dates'
import type { ConciergeState } from '../../state/searchMachine'
import { demoLabel, type DemoNote, type useConcierge } from '../../state/useConcierge'
import { EvidenceRow } from '../HotelCard/EvidenceRow'
import { HeartIcon } from '../Icons/ActionIcons'
import { useMediaQuery } from '../../state/useMediaQuery'
import { ViewToggle, type ResultsView } from './ViewToggle'
import { CardStack } from './CardStack'
import { ColumnsView } from './ColumnsView'
import { CompareDialog } from './CompareDialog'
import { EmptyState } from './EmptyState'
import { HowWeKnow } from './HowWeKnow'
import { QueryPanel } from './QueryPanel'
import styles from './SearchResults.module.css'

type Actions = ReturnType<typeof useConcierge>['actions']

interface Props {
  state: ConciergeState
  actions: Actions
  reduced: boolean
  speechSupported: boolean
  compareOpen: boolean
  onCompareOpen: (open: boolean) => void
  /** Подпись текущего шага демо; focus подсвечивает нужный блок. */
  demoNote?: DemoNote | null
}

export function SearchResults({ state, actions, reduced, speechSupported, compareOpen, onCompareOpen, demoNote }: Props) {
  const desktop = useMediaQuery('(min-width: 900px)')
  const [view, setView] = useState<ResultsView>('cards')
  const columns = desktop && view === 'columns'
  const [details, setDetails] = useState<RankedHotel | null>(null)
  // Окно «подробнее» открыто из избранного: там есть ссылка на карточку в подборке.
  const [detailsFromFav, setDetailsFromFav] = useState(false)
  // Переход в карточку отеля: закрываем окна, показываем вид «Карточки» и ставим колоду на этот отель.
  const goToHotel = (h: RankedHotel) => {
    onCompareOpen(false)
    setFavOpen(false)
    setDetails(null)
    setView('cards')
    actions.goToHotel(h.hotel_id)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
  const [favOpen, setFavOpen] = useState(false)
  // Демо показывает «подробнее» отеля из своей подписи (его может не быть в подборке) и закрывает окно, когда подпись сменилась.
  const demoHotel = demoNote?.hotel ?? null
  const demoOpened = useRef(false)
  useEffect(() => {
    if (demoHotel) {
      demoOpened.current = true
      setDetailsFromFav(false)
      setDetails(demoHotel)
    } else if (demoOpened.current) {
      demoOpened.current = false
      setDetails(null)
    }
  }, [demoHotel])
  const favorites = state.favorites.map((id) => state.known[id]).filter((r): r is RankedHotel => Boolean(r))
  const { from, nights } = datesOf(state.criteria)
  const windows = useMemo(() => buildWindows(from, nights), [from, nights])

  const panel = (
    <QueryPanel
      criteria={state.criteria}
      persona={state.persona}
      personaSource={state.personaManual ? 'request' : state.personaSource}
      parser={state.parser}
      relaxations={state.relaxations}
      listening={state.dictating}
      transcript={state.transcript}
      speechSupported={speechSupported}
      micError={state.error === 'speech_empty' || state.error === 'speech_denied' ? state.error : null}
      onSet={actions.setCriterion}
      onRemove={actions.removeCriterion}
      onRelax={(r) => actions.relax(r.key, r.action)}
      onToggleDictate={() => {
        if (state.dictating) actions.stopListening()
        else actions.startListening('dictate')
      }}
      onAdd={actions.addCriterion}
      onRefresh={actions.refresh}
      refreshing={state.refreshing}
      dirty={state.dirty}
      startOpen={state.phase === 'empty'}
      forceOpen={demoNote?.focus === 'panel'}
    />
  )

  if (state.phase === 'empty') {
    return (
      <div className={styles.emptyWrap}>
        {panel}
        <EmptyState relaxations={state.relaxations} onRelax={(r) => actions.relax(r.key, r.action)} onNew={actions.reset} />
      </div>
    )
  }

  return (
    <div className={`${styles.wrap} ${columns ? styles.wrapCols : ''}`} data-demo-focus={demoNote?.focus}>
      {demoNote && !(!columns && (demoNote.focus === 'evidence' || demoNote.focus === 'tradeoff')) && (
        <p className={styles.demoNote} data-part={demoNote.part} role="status" aria-live="polite">
          <strong>{demoLabel(demoNote)}</strong>
          {demoNote.text}
        </p>
      )}
      {panel}
      <div className={styles.stageWrap}>
      {desktop && (
        <div className={styles.toolbar}>
          <button type="button" className={styles.toolBtn} onClick={() => setFavOpen(true)} title="Мои фавориты" aria-label={`Мои фавориты (${favorites.length})`}>
            <HeartIcon filled={favorites.length > 0} size={22} />
            {favorites.length > 0 && <span className="num">{favorites.length}</span>}
          </button>
          <button type="button" className={styles.toolBtn} onClick={() => onCompareOpen(true)}>Сравнить</button>
          <ViewToggle value={view} onChange={setView} />
        </div>
      )}
      {columns ? (
        <ColumnsView
          hotels={state.deckIds.map((id) => state.known[id]).filter((r): r is RankedHotel => Boolean(r))}
          favorites={favorites}
          found={state.found}
          loadingMore={state.loadingMore}
          windows={windows}
          persona={state.persona}
          criteria={state.criteria.map(toApi)}
          favoriteIds={state.favorites}
          allCriteria={state.criteria}
          onMore={actions.loadMore}
          onCompare={() => onCompareOpen(true)}
          onFavorite={actions.favorite}
          onDetails={(h) => { actions.trackOpened(h.hotel_id); setDetailsFromFav(false); setDetails(h) }}
          onPay={(h, price) => actions.openCheckout(h.hotel_id, price)}
        />
      ) : (
      <CardStack
        deckIds={state.deckIds}
        cursor={state.cursor}
        hotels={state.hotels}
        found={state.found}
        loadingMore={state.loadingMore}
        windows={windows}
        favorites={state.favorites}
        refreshing={state.refreshing}
        criteria={state.criteria}
        reduced={reduced}
        onMore={actions.loadMore}
        onDismiss={actions.dismiss}
        onNav={actions.go}
        onFavorite={actions.favorite}
        onDetails={(h) => { actions.trackOpened(h.hotel_id); setDetailsFromFav(false); setDetails(h) }}
        onPay={(h, price) => actions.openCheckout(h.hotel_id, price)}
        onShift={actions.trackDatesShifted}
        onFavorites={() => setFavOpen(true)}
        onCompare={() => onCompareOpen(true)}
        favoritesCount={favorites.length}
        demoNote={demoNote}
      />
      )}
      </div>
      <CompareDialog open={compareOpen} onOpenChange={onCompareOpen} hotels={favorites} persona={state.persona} criteria={state.criteria.map(toApi)} onGoToHotel={goToHotel} />
      <Dialog.Root open={favOpen} onOpenChange={setFavOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className={styles.overlay} />
          <Dialog.Content className={styles.dialog}>
            <Dialog.Close className={styles.close} aria-label="Закрыть">✕</Dialog.Close>
            <Dialog.Title className="balance">Мои фавориты</Dialog.Title>
            <Dialog.Description className="sr-only">Отели, отмеченные сердечком</Dialog.Description>
            {favorites.length === 0 ? (
              <p className={styles.dialogNote}>Пока пусто. Нажмите сердечко на карточке, чтобы сохранить отель.</p>
            ) : (
              <ul className={styles.favList}>
                {favorites.map((r) => (
                  <li key={r.hotel_id} className={styles.favItem}>
                    <div>
                      <strong>{r.name}</strong>
                      <p className={styles.dialogNote}>
                        {midPrice(r) === null ? 'цена неизвестна' : `около ${formatRub(midPrice(r) ?? 0)} за ночь (Демо-данные)`}
                      </p>
                    </div>
                    <button type="button" className={styles.small} onClick={() => { setFavOpen(false); actions.trackOpened(r.hotel_id); setDetailsFromFav(true); setDetails(r) }}>подробнее</button>
                  </li>
                ))}
              </ul>
            )}
            {favorites.length >= 2 && (
              <button type="button" className={styles.endPrimary} onClick={() => { setFavOpen(false); onCompareOpen(true) }}>Сравнить отели</button>
            )}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
      <Dialog.Root open={details !== null} onOpenChange={(o) => !o && setDetails(null)}>
        <Dialog.Portal>
          <Dialog.Overlay className={styles.overlay} />
          <Dialog.Content className={styles.dialog}>
            <Dialog.Close className={styles.close} aria-label="Закрыть">✕</Dialog.Close>
            <Dialog.Title className="balance">{details?.name}</Dialog.Title>
            {details && detailsFromFav && (
              <button type="button" className={styles.cardLink} onClick={() => goToHotel(details)}>Перейти в карточку отеля</button>
            )}
            <Dialog.Description className={styles.dialogNote}>Полный разбор по Вашим критериям. Нажмите на строку, чтобы раскрыть источник. Цена, наличие и оплата — Демо-данные.</Dialog.Description>
            <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
              {details && evidenceItems(details).map((i) => <EvidenceRow key={i.column.key} inline item={i} hotelId={details.hotel_id} />)}
            </ul>
            {details && <HowWeKnow hotelId={details.hotel_id} />}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  )
}
