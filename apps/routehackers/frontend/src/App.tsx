import { useConcierge } from './state/useConcierge'
import { AppHeader } from './components/Shell/AppHeader'
import { ConciergeStage } from './components/Shell/ConciergeStage'
import { SearchResults } from './components/SearchResults/SearchResults'
import { CheckoutDialog } from './components/Checkout/CheckoutDialog'
import { ConfirmHomeDialog } from './components/Shell/ConfirmHomeDialog'
import { useEffect, useRef, useState } from 'react'
import { clearDraft } from './components/VoiceSearch/VoiceSearch'
import styles from './App.module.css'

export default function App() {
  const { state, actions, reduced, speechSupported, demoNote, demoActive } = useConcierge()
  // Клик по логотипу: сброс и новое монтирование сцены (поле ввода очищается).
  const [homeKey, setHomeKey] = useState(0)
  const [compareOpen, setCompareOpen] = useState(false)
  // Кнопка «назад» браузера. Пока есть запрос (плашки, поиск, выдача), в истории стоит одна «охранная» запись:
  // «назад» её не покидает, а спрашивает подтверждение; после подтверждения запрос обнуляется (поле пустое, плашек нет).
  // На чистой главной охранной записи нет, и «назад» работает как обычно. Одна запись на весь запрос, поэтому
  // повторные поиски и смена персоны не копят записи, и предупреждение одинаково работает для всех персон.
  const phaseRef = useRef(state.phase)
  phaseRef.current = state.phase
  const guard = useRef(false)
  const swallow = useRef(false)
  const [confirmHome, setConfirmHome] = useState(false)
  // Поиск начался (в том числе из демо или после голоса): черновик поля больше не нужен, на главной не должно остаться чужого текста.
  useEffect(() => {
    if (state.phase === 'searching') clearDraft()
  }, [state.phase])
  useEffect(() => {
    const hasQuery = ['clarifying', 'searching', 'results', 'empty', 'checkout'].includes(state.phase)
    if (hasQuery && !guard.current) {
      history.pushState({ sozvezdie: 'query' }, '')
      guard.current = true
    } else if (state.phase === 'idle' && guard.current) {
      // Запрос обнулён: убираем охранную запись, чтобы «назад» снова вело со страницы без лишних нажатий.
      guard.current = false
      swallow.current = true
      history.back()
    }
  }, [state.phase])
  useEffect(() => {
    const onPop = () => {
      if (swallow.current) {
        swallow.current = false
        return
      }
      const p = phaseRef.current
      if (p === 'idle' || p === 'listening' || p === 'error') return
      // Вернуть охранную запись на место и спросить, сбрасывать ли запрос.
      history.pushState({ sozvezdie: 'query' }, '')
      setConfirmHome(true)
    }
    const onUnload = (e: BeforeUnloadEvent) => {
      if (phaseRef.current !== 'idle') e.preventDefault()
    }
    window.addEventListener('popstate', onPop)
    window.addEventListener('beforeunload', onUnload)
    return () => {
      window.removeEventListener('popstate', onPop)
      window.removeEventListener('beforeunload', onUnload)
    }
  }, [])
  const day = state.phase === 'results' || state.phase === 'empty' || state.phase === 'checkout'
  const hotelName = (state.checkout ? state.known[state.checkout.hotelId]?.name : undefined) ?? ''
  return (
    <div className={`${styles.app} ${day ? styles.day : ''}`} data-theme={day ? 'day' : 'night'} data-persona={state.persona}>
      <div className={styles.sky} aria-hidden="true" />
      <div className={styles.content}>
        <AppHeader persona={state.persona} locked={day || demoActive} onPersona={(p) => {
          if (p === state.persona) return
          // На стартовом экране смена персоны начинает запрос заново: прежний текст и плашки сбрасываются.
          if (!day) {
            actions.stopListening()
            actions.reset()
            clearDraft()
            setHomeKey((k) => k + 1)
          }
          actions.setPersona(p)
        }} onHome={() => {
          actions.reset()
          clearDraft()
          setHomeKey((k) => k + 1)
        }} />
        <main className={styles.main}>
          {day ? (
            <SearchResults state={state} actions={actions} reduced={reduced} speechSupported={speechSupported} compareOpen={compareOpen} onCompareOpen={setCompareOpen} demoNote={demoNote} />
          ) : (
            <ConciergeStage
              key={homeKey}
              state={state}
              actions={actions}
              reduced={reduced}
              speechSupported={speechSupported}
              demoNote={demoNote}
              onDemo={() => {
                // Демо всегда начинается с чистого поля и без плашек, даже если оно уже шло или запрос набран.
                actions.stopListening()
                actions.reset()
                clearDraft()
                setHomeKey((k) => k + 1)
                window.setTimeout(actions.playDemo, 50)
              }}
            />
          )}
        </main>
      </div>
      <ConfirmHomeDialog
        open={confirmHome}
        onCancel={() => setConfirmHome(false)}
        onConfirm={() => {
          setConfirmHome(false)
          // Запрос обнуляется полностью: пустое поле, без плашек.
          actions.stopListening()
          actions.reset()
          clearDraft()
          setHomeKey((k) => k + 1)
        }}
      />
      <CheckoutDialog state={state} hotelName={hotelName} onConfirm={actions.confirmPrice} onClose={actions.closeCheckout} />
    </div>
  )
}
