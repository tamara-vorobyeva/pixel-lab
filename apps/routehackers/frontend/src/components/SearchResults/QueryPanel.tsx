import { useEffect, useState } from 'react'
import * as Slider from '@radix-ui/react-slider'
import type { Criterion, Persona, Relaxation } from '../../domain/types'
import type { SearchResponse } from '../../api/types'
import { labelFor } from '../../api/mapping'
import { formatRub } from '../../services/dates'
import { MAX_BUDGET, MIN_BUDGET } from '../../services/clarify'
import { PERSONA_LABEL } from '../../services/ranking/personas'
import { CriteriaTag } from '../CriteriaTags/CriteriaTag'
import { MicButton } from '../MicButton/MicButton'
import { useMediaQuery } from '../../state/useMediaQuery'
import styles from './SearchResults.module.css'

interface Props {
  criteria: Criterion[]
  persona: Persona
  personaSource: SearchResponse['persona_source'] | null
  parser: SearchResponse['parser'] | null
  relaxations: Relaxation[]
  listening: boolean
  transcript: string
  speechSupported: boolean
  micError: 'speech_empty' | 'speech_denied' | null
  onSet: (id: string, patch: Partial<Criterion>, silent?: boolean) => void
  onRemove: (id: string) => void
  onRelax: (r: Relaxation) => void
  onToggleDictate: () => void
  onAdd: (c: Criterion, silent?: boolean) => void
  onRefresh: () => void
  refreshing: boolean
  /** Есть правка без пересчёта: только тогда показываем кнопку обновления. */
  dirty: boolean
  /** Панель раскрыта сразу (пустая выдача); по умолчанию свёрнута. */
  startOpen?: boolean
  /** Принудительно раскрыть (шаг демо про правку плашек). */
  forceOpen?: boolean
}

const SOURCE_TEXT: Record<SearchResponse['persona_source'], string> = {
  request: 'выбрана Вами',
  query: 'определена по словам запроса',
  default: 'по умолчанию',
}

/** Запрос остаётся рядом с результатами: плашки правятся на месте, выдача пересчитывается сразу. */
export function QueryPanel({ criteria, persona, personaSource, relaxations, listening, transcript, speechSupported, micError, onSet, onRemove, onRelax, onToggleDictate, onAdd, onRefresh, refreshing, dirty, startOpen = false, forceOpen = false }: Props) {
  const [open, setOpen] = useState(startOpen)
  // Демо правит плашки на втором экране: к этому шагу панель раскрывается сама.
  useEffect(() => {
    if (forceOpen) setOpen(true)
  }, [forceOpen])
  // На десктопе большой глобус стоит справа от бюджета; на телефоне — маленький в шапке панели.
  const desktop = useMediaQuery('(min-width: 900px)')
  const mic = (size: 'sm' | 'md') => (
    <MicButton
      size={size}
      listening={listening}
      onToggle={onToggleDictate}
      tooltip="Нажмите и говорите · Длинное нажатие - начать поиск"
      label={listening ? 'Голосовая правка запроса: нажмите, чтобы закончить' : 'Голосовая правка запроса: нажмите и скажите, что поменять'}
    />
  )
  const budget = criteria.find((c) => c.kind === 'budget')
  const tags = criteria
  const budgetValue = typeof budget?.value === 'number' ? budget.value : MAX_BUDGET
  const foldBtn = (
    <button type="button" className={styles.foldBtn} aria-expanded={open} onClick={() => setOpen((o) => !o)} aria-label={open ? 'Свернуть запрос' : 'Показать плашки запроса'}>
      <svg className={open ? styles.foldUp : undefined} width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
        <path d="M3 6l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </button>
  )
  return (
    <aside className={`${styles.panel} ${open ? "" : styles.panelClosed}`} aria-label="Мой запрос">
      <div className={styles.panelHead}>
        <h2 className={styles.panelTitle}>Мой запрос</h2>
        <div className={styles.panelActions}>
          {speechSupported && !open && listening && mic('sm')}
          {!open && foldBtn}
        </div>
      </div>
      {open && (
        <p className={styles.persona}>
          Персона: <strong>{PERSONA_LABEL[persona]}</strong>
          {personaSource ? ` (${SOURCE_TEXT[personaSource]})` : ''}
        </p>
      )}
      {speechSupported && listening && (
        <p className={styles.micBubble} role="status" aria-live="polite">
          <i className={styles.micPulse} aria-hidden="true" />
          {transcript || 'Слушаю… нажмите на кнопку, чтобы закончить'}
        </p>
      )}
      {open && (
      <>
      <ul className={styles.tagsRow}>
        {tags.map((c) => (
          <li key={c.id}>
            <CriteriaTag criterion={c} variant="compact" onSet={onSet} onRemove={onRemove} onDictate={onToggleDictate} />
          </li>
        ))}
      </ul>
      <p className={styles.legend}>Залитый — обязательно · контур — желательно · пунктир — значение по умолчанию. Нажмите на плашку, чтобы изменить приоритет. х - удалить</p>
      {relaxations.length > 0 && (
        <ul className={`${styles.relaxHints} ${refreshing ? styles.refreshing : ''}`} aria-label="Что даст смягчение условий">
          {relaxations.filter((r) => r.key !== 'budget').map((r) => (
            <li key={r.key}>
              <button type="button" className={styles.linkBtn} onClick={() => onRelax(r)}>
                Без «{labelFor(r.key, undefined)}» найдётся {r.found}
              </button>
            </li>
          ))}
        </ul>
      )}

      <div className={styles.budgetRow}>
      <div className={styles.slider}>
        <div className={styles.sliderLabel}>
          <span id="sl-budget" className={styles.sliderName}><i className={styles.dot} data-dot aria-hidden="true" />Бюджет за ночь (Демо-данные)</span>
          <span className="num">{budget ? `до ${formatRub(budgetValue)}` : 'без ограничения'}</span>
        </div>
        <Slider.Root
          className={styles.root}
          min={MIN_BUDGET}
          max={MAX_BUDGET}
          step={500}
          value={[budgetValue]}
          onValueChange={([v]) => {
            // Плашка бюджета появляется и меняется сразу, а подборка пересчитывается кнопкой «Обновить подборку».
            if (budget) onSet(budget.id, { value: v, label: labelFor('budget', v), hint: undefined, importance: budget.importance === 'assumed' ? 'must' : budget.importance }, true)
            else onAdd({ id: 'budget', kind: 'budget', label: labelFor('budget', v), importance: 'must', value: v }, true)
          }}
          aria-labelledby="sl-budget"
        >
          <Slider.Track className={styles.track}><Slider.Range className={styles.range} /></Slider.Track>
          <Slider.Thumb className={styles.thumb} aria-label="Бюджет за ночь" />
        </Slider.Root>
      </div>
      </div>

      {!speechSupported && <p className={styles.micNote}>Голосовой ввод недоступен в этом браузере — меняйте плашки нажатием.</p>}
      {micError === 'speech_denied' && <p className={styles.micNote} role="alert">Нет доступа к микрофону. Проверьте разрешение для микрофона в настройках своего устройства и браузера, затем нажмите на микрофон ещё раз.</p>}
      </>
      )}

      {/* Всплывает у нижнего края панели «Мой запрос» только пока есть правка без пересчёта. */}
      {(dirty || refreshing) && (
        <button type="button" className={styles.refreshPanel} disabled={refreshing} onClick={onRefresh}>
          {refreshing ? 'Обновляю…' : 'Обновить подборку'}
        </button>
      )}

      {open && <div className={styles.panelFold}>{speechSupported && mic(desktop ? 'md' : 'sm')}{foldBtn}</div>}
    </aside>
  )
}
