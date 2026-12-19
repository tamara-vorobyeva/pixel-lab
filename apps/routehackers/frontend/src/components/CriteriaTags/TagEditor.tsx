import { useState, type ReactNode } from 'react'
import * as Popover from '@radix-ui/react-popover'
import * as ToggleGroup from '@radix-ui/react-toggle-group'
import type { Criterion } from '../../domain/types'
import { descriptionOf, guestsLabel, hasImportanceSwitch, isoDate, labelFor, type DatesValue } from '../../api/mapping'
import { addDays, formatRangeFull, nextWeekRange, weekendRange } from '../../services/dates'
import { BUDGET_OPTIONS } from '../../services/clarify'
import styles from './TagEditor.module.css'

interface Option {
  label: string
  patch: Partial<Criterion>
  selected: boolean
}

interface Props {
  criterion: Criterion
  onSet: (patch: Partial<Criterion>) => void
  onRemove: () => void
  /** Голосовая правка этой плашки. */
  onDictate: () => void
  children: ReactNode
}

function optionsFor(c: Criterion, now: Date): Option[] {
  switch (c.kind) {
    case 'dates': {
      const cur = c.value as DatesValue | undefined
      const wk = weekendRange(now)
      const nw = nextWeekRange(now)
      const later = addDays(nw.from, 7)
      const make = (from: Date, nights: number, name: string): Option => {
        const value: DatesValue = { from: isoDate(from), nights }
        return {
          label: `${name} · ${formatRangeFull(from, nights)}`,
          patch: { value, label: labelFor('dates', value), hint: undefined },
          selected: cur?.from === value.from && cur?.nights === nights,
        }
      }
      return [make(wk.from, wk.nights, 'Выходные'), make(nw.from, nw.nights, 'Следующая неделя'), make(later, nw.nights, 'Через неделю')]
    }
    case 'guests':
      return [1, 2, 3, 4].map((n) => ({ label: guestsLabel(n), patch: { value: n, label: guestsLabel(n), hint: undefined }, selected: c.value === n }))
    case 'budget':
      return BUDGET_OPTIONS.map((v) => ({ label: labelFor('budget', v), patch: { value: v, label: labelFor('budget', v), hint: undefined }, selected: c.value === v }))
    default:
      return []
  }
}

/**
 * Окно правки плашки: готовые значения, важность одним кликом, голос для своего, «Убрать».
 * После выбора плашка становится пользовательской (контур); обратно в пунктир — только значение по умолчанию.
 */
export function TagEditor({ criterion, onSet, children }: Props) {
  const [open, setOpen] = useState(false)
  const [showDesc, setShowDesc] = useState(false)
  const description = descriptionOf(criterion.kind)
  const options = optionsFor(criterion, new Date())
  const pick = (patch: Partial<Criterion>) => {
    // Число гостей и даты не отсекают отели: после правки они просто «заданы пользователем».
    const importance = criterion.importance === 'assumed' ? (criterion.kind === 'budget' ? 'must' : 'wish') : criterion.importance
    onSet({ ...patch, importance })
    setOpen(false)
  }
  return (
    <Popover.Root open={open} onOpenChange={(o) => { setOpen(o); if (!o) setShowDesc(false) }}>
      <Popover.Trigger asChild>{children}</Popover.Trigger>
      <Popover.Portal>
        <Popover.Content className={styles.pop} sideOffset={8} collisionPadding={12} aria-label={`Правка: ${criterion.label}`}>
          <p className={styles.title}>{criterion.label}</p>
          {criterion.importance === 'assumed' && <p className={styles.heard}>Значение по умолчанию</p>}
          {description && (
            <div>
              <button type="button" className={styles.descToggle} aria-expanded={showDesc} onClick={() => setShowDesc((v) => !v)}>
                Описание критерия
              </button>
              {showDesc && <p className={styles.desc}>{description}</p>}
            </div>
          )}

          {options.length > 0 && (
            <div className={styles.options}>
              {options.map((o) => (
                <button key={o.label} type="button" className={`${styles.option} ${o.selected ? styles.optionOn : ''}`} aria-pressed={o.selected} onClick={() => pick(o.patch)}>
                  {o.label}
                </button>
              ))}
            </div>
          )}

          {hasImportanceSwitch(criterion.kind) && (
            <>
              <ToggleGroup.Root
                type="single"
                value={criterion.importance === 'must' ? 'must' : 'wish'}
                onValueChange={(v) => {
                  if (v === 'must' || v === 'wish') onSet({ importance: v })
                }}
                className={styles.importance}
                aria-label="Важность"
              >
                <ToggleGroup.Item value="wish" className={styles.imp}>Желательно</ToggleGroup.Item>
                <ToggleGroup.Item value="must" className={styles.imp}>Обязательно</ToggleGroup.Item>
              </ToggleGroup.Root>
              <p className={styles.heard}>
                Обязательно - отели, которые не подходят, будут исключены из подборки.
                {criterion.kind !== 'budget' && ' Если данных нет или данные неподтвержденные, отель остается в выдаче, но ниже.'}
              </p>
            </>
          )}

          <Popover.Arrow className={styles.arrow} />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
