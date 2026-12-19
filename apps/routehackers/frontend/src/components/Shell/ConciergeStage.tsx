import { useLayoutEffect, useRef, useState } from 'react'
import * as Popover from '@radix-ui/react-popover'
import type { ErrorKind } from '../../domain/types'
import type { ConciergeState } from '../../state/searchMachine'
import { demoLabel, type DemoNote, type useConcierge } from '../../state/useConcierge'
import { ClarifyPrompt } from '../ClarifyPrompt/ClarifyPrompt'
import { CriteriaTags } from '../CriteriaTags/CriteriaTags'
import { IslandSearchAnimation } from '../IslandSearchAnimation/IslandSearchAnimation'
import type { Pt } from '../IslandSearchAnimation/geometry'
import { VoiceSearch } from '../VoiceSearch/VoiceSearch'
import { PERSONA_COPY } from '../../services/ranking/personas'
import styles from './ConciergeStage.module.css'

const CHARACTERISTICS = ['Тишина ночью', 'Сторона номера: двор или улица', 'Шумоизоляция', 'Ночной транспорт', 'Еда допоздна', 'Офисы и коворкинги', 'Парк рядом', 'kids-friendly']

type Actions = ReturnType<typeof useConcierge>['actions']

interface Props {
  state: ConciergeState
  actions: Actions
  reduced: boolean
  speechSupported: boolean
  /** Повторное «Запустить демо»: App сначала обнуляет поиск. */
  onDemo?: () => void
  /** Подпись текущего шага демо: что сейчас происходит и зачем. */
  demoNote?: DemoNote | null
}

const ERROR_TEXT: Record<ErrorKind, string> = {
  speech_denied: 'Нет доступа к микрофону. Проверьте разрешение в настройках устройства и браузера и нажмите на микрофон ещё раз. Или напишите запрос в текстовом поле.',
  speech_network: 'Браузер не смог связаться с сервисом распознавания речи (нужен интернет; в части сетей сервис недоступен). Напишите запрос в текстовом поле.',
  speech_no_mic: 'Микрофон не найден. Подключите его или напишите запрос в текстовом поле.',
  speech_unsupported: 'Голосовой ввод не поддерживается в этом браузере. Напишите запрос или нажмите «Запустить демо».',
  speech_empty: 'Не удалось найти ничего из того, что система умеет оценивать. Сейчас оцениваются 8 характеристик: тишина ночью, сторона номера, шумоизоляция, ночной транспорт, еда допоздна, офисы и коворкинги, парк рядом, kids-friendly. Опишите, что важно, или нажмите «Запустить демо».',
  search_failed: 'Поиск не удался. Критерии сохранены — можно повторить.',
}

function statusText(s: ConciergeState): string {
  switch (s.phase) {
    case 'listening':
      return 'Слушаю…'
    case 'clarifying':
      return s.criteria.length === 0
        ? 'Критериев не осталось — скажите или напишите запрос.'
        : 'Вот что удалось выделить из запроса. Нажмите на плашку, чтобы подтвердить или изменить значение.'
    case 'searching':
      // Реальные шаги из трассы planner показываем по мере прихода; пока трассы нет — нейтральный статус.
      return s.steps.length > 0 ? s.steps[s.steps.length - 1] : s.status
    case 'error':
      return s.error ? ERROR_TEXT[s.error] : ''
    default:
      return ''
  }
}

/** «Ночное небо»: ввод, плашки критериев, уточнения и ход поиска в одной сцене. Поиск стартует только по кнопке. */
export function ConciergeStage({ state, actions, reduced, speechSupported, onDemo, demoNote }: Props) {
  const areaRef = useRef<HTMLDivElement>(null)
  const [origins, setOrigins] = useState<Record<string, Pt>>({})
  const { phase, anim } = state
  const searching = phase === 'searching'

  // Центры плашек — точки старта для превращения «плашка → точка».
  useLayoutEffect(() => {
    if (!(phase === 'searching' && anim === 'gather')) return
    const root = areaRef.current
    if (!root) return
    const box = root.getBoundingClientRect()
    const next: Record<string, Pt> = {}
    root.querySelectorAll<HTMLElement>('[data-criterion-id]').forEach((el) => {
      const r = el.getBoundingClientRect()
      next[el.dataset.criterionId ?? ''] = { x: r.left + r.width / 2 - box.left, y: r.top + r.height / 2 - box.top }
    })
    setOrigins(next)
  }, [phase, anim, state.searchId])
  const showHero = state.criteria.length === 0 && (phase === 'idle' || phase === 'error')
  const status = searching || demoNote ? '' : statusText(state)
  const copy = PERSONA_COPY[state.persona]

  return (
    <section className={styles.stage} onClick={searching ? actions.skipAnimation : undefined} aria-label="Голосовой консьерж">
      <div ref={areaRef} className={styles.area}>
        {showHero && (
          <div className={styles.hero}>
            <h1 className={styles.title}>{copy.title}</h1>
            <p className={styles.lead}>{copy.lead}</p>
            <p className={styles.tip}>Скажите или напишите, например: «{copy.example}»</p>
            <p className={styles.scope}>
              Берлин · 56 отелей · 8 характеристик
              <Popover.Root>
                <Popover.Trigger asChild>
                  <button type="button" className={styles.scopeBtn}>Какие?</button>
                </Popover.Trigger>
                <Popover.Portal>
                  <Popover.Content className={styles.scopePop} sideOffset={8} collisionPadding={12}>
                    <strong>Берлин, 1 км вокруг Hackescher Markt. Оцениваем:</strong>
                    <ul>{CHARACTERISTICS.map((c) => <li key={c}>{c}</li>)}</ul>
                    <Popover.Arrow className={styles.scopeArrow} />
                  </Popover.Content>
                </Popover.Portal>
              </Popover.Root>
            </p>
          </div>
        )}
        <CriteriaTags
          criteria={state.criteria}
          collapsing={searching && anim === 'gather'}
          hidden={searching && anim !== 'gather'}
          reducedMotion={reduced}
          onSet={actions.setCriterion}
          onRemove={actions.removeCriterion}
          onDictate={() => actions.startListening('dictate')}
        />
        {searching && (
          <p className={styles.stepLine} role="status" aria-live="polite">
            {statusText(state)}
          </p>
        )}
        <IslandSearchAnimation
          phase={searching ? anim : 'idle'}
          criteria={state.criteria}
          origins={origins}
          progress={state.progress}
          reducedMotion={reduced}
          onPhaseEnd={actions.onAnimPhaseEnd}
        />
      </div>

      <div className={styles.dock}>
        {demoNote && !searching && (
          <p className={styles.demoNote} data-part={demoNote.part} role="status" aria-live="polite">
            <strong>{demoLabel(demoNote)}</strong>
            {demoNote.text}
          </p>
        )}
        <p className={`${styles.status} ${phase === 'error' && status ? styles.toast : ''}`} role={phase === 'error' ? 'alert' : 'status'} aria-live="polite">
          {status}
        </p>
        {phase === 'error' && state.error === 'search_failed' && (
          <button type="button" className={styles.retry} onClick={actions.retrySearch}>
            Повторить поиск
          </button>
        )}
        {phase === 'clarifying' && state.criteria.length > 0 && (
          <ClarifyPrompt
            clarifications={state.clarifications}
            onAnswer={actions.answerClarify}
            onDismiss={actions.dismissClarify}
          />
        )}
        {searching ? (
          <p className={styles.skip}>Нажмите в любом месте или Esc, чтобы пропустить анимацию</p>
        ) : (
          <VoiceSearch
            listening={phase === 'listening'}
            transcript={state.transcript}
            speechSupported={speechSupported}
            hideHint={!!demoNote}
            example={copy.example}
            speechFailed={phase === 'error' && state.error !== 'search_failed'}
            initialText={state.transcript}
            onStart={() => actions.startListening('main')}
            onStop={actions.stopListening}
            onLaunch={actions.launch}
            onStopAndLaunch={actions.stopAndLaunch}
            onDictationPrefix={actions.setDictationPrefix}
            onType={actions.typeText}
            onPlayDemo={onDemo ?? actions.playDemo}
          />
        )}
      </div>
    </section>
  )
}
