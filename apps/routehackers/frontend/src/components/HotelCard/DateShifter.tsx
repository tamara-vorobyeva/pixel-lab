import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import type { DateWindow, WindowAvailability } from '../../domain/types'
import styles from './HotelCard.module.css'

interface Props {
  windows: DateWindow[]
  availability: Record<string, WindowAvailability>
  /** Окно, выбранное пользователем в запросе. */
  initialId: string
  value: string
  onChange: (windowId: string, auto: boolean) => void
}

/**
 * Гибкие даты (M8). Если на выбранные даты мест нет, AI сам сдвигает период
 * и объясняет это — пользователю не нужно возвращаться в поиск.
 * TODO(api): наличие приходит из Bulk Availability; сейчас — демо (services/demoAvailability.ts).
 */
export function DateShifter({ windows, availability, initialId, value, onChange }: Props) {
  const reduced = useReducedMotion() ?? false
  const [hint, setHint] = useState<string | null>(null)
  const onChangeRef = useRef(onChange)
  onChangeRef.current = onChange
  const label = (id: string) => windows.find((w) => w.id === id)?.label ?? ''

  // Автосдвиг на ближайшее свободное окно.
  useEffect(() => {
    setHint(null)
    if (availability[initialId]?.free) return
    const next = windows.find((w) => availability[w.id]?.free)
    if (!next) {
      setHint(`На ${label(initialId)} и ближайшие недели мест нет.`)
      return
    }
    const t = setTimeout(
      () => {
        const disc = availability[next.id].discountPct
        setHint(`${label(initialId)} всё занято, есть ${next.label}${disc ? ` — на ${disc}% дешевле` : ''}.`)
        onChangeRef.current(next.id, true)
      },
      reduced ? 0 : 700,
    )
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialId, windows, availability, reduced])

  const index = windows.findIndex((w) => w.id === value)
  const go = (delta: number) => {
    const next = windows[index + delta]
    if (!next) return
    setHint(availability[next.id]?.free ? null : `Нет мест на ${next.label}.`)
    onChange(next.id, false)
  }
  const cur = availability[value]

  return (
    <div className={styles.shifter}>
      <div className={styles.shifterRow} role="group" aria-label="Даты поездки">
        <button type="button" className={styles.shiftBtn} onClick={() => go(-1)} disabled={index <= 0} aria-label="Раньше на неделю">
          ‹
        </button>
        <div className={`${styles.shiftLabel} num`}>
          <AnimatePresence mode="wait" initial={false}>
            <motion.span
              key={value}
              initial={{ opacity: 0, x: reduced ? 0 : 8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: reduced ? 0 : -8 }}
              transition={{ duration: 0.15 }}
              className={cur?.free ? undefined : styles.busy}
            >
              {label(value)}
              {!cur?.free && ' · занято'}
              {cur?.free && cur.discountPct ? ` · −${cur.discountPct}%` : ''}
            </motion.span>
          </AnimatePresence>
        </div>
        <button type="button" className={styles.shiftBtn} onClick={() => go(1)} disabled={index >= windows.length - 1} aria-label="Позже на неделю">
          ›
        </button>
      </div>
      <p className={styles.shiftHint} aria-live="polite">
        {hint}
      </p>
    </div>
  )
}
