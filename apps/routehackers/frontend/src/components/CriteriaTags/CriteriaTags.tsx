import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import type { Criterion } from '../../domain/types'
import { CriteriaTag } from './CriteriaTag'
import styles from './CriteriaTags.module.css'

interface Slot {
  x: number
  y: number
}

function mulberry32(seed: number) {
  let a = seed
  return () => {
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Слоты «вразнобой»: сетка со случайным смещением и перемешиванием. Положение стабильно. */
const MIN_PITCH_PX = 56

function buildSlots(cols: number, rows: number, height: number): Slot[] {
  const rnd = mulberry32(cols * 131 + rows)
  const slots: Slot[] = []
  // На телефоне (2 колонки) облако начинается выше: зазор до верха экрана короче на ~20 %.
  const top = cols >= 3 ? 46 : 37
  const span = 98 - top
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      slots.push({
        x: ((c + 0.5) / cols) * 100 + (rnd() - 0.5) * (100 / cols) * 0.04,
        y: top + ((r + 0.5) / rows) * span + (rnd() - 0.5) * (span / rows) * 0.08,
      })
    }
  }
  for (let i = slots.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1))
    ;[slots[i], slots[j]] = [slots[j], slots[i]]
  }
  // На широком экране (3 колонки) плашки собираем ближе к центру сцены.
  if (cols >= 3) for (const s of slots) { s.x = 50 + (s.x - 50) * 0.78; s.y = 72 + (s.y - 72) * 0.85 }
  // Плашки (44 px + зазор) не должны налезать друг на друга по вертикали, даже на низком экране:
  // если шаг рядов меньше MIN_PITCH_PX, растягиваем облако вверх от нижнего ряда (сверху место свободно).
  const maxY = Math.max(...slots.map((s) => s.y))
  const pitchPx = (span / rows) * (cols >= 3 ? 0.85 : 1) * (height / 100)
  if (height > 0 && pitchPx < MIN_PITCH_PX) {
    const fix = MIN_PITCH_PX / pitchPx
    for (const s of slots) s.y = Math.max(4, maxY - (maxY - s.y) * fix)
  }
  return slots
}

const hash = (s: string) => [...s].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) >>> 0, 7)

interface Props {
  criteria: Criterion[]
  /** Плашки сжимаются в точки (фаза gather). */
  collapsing: boolean
  /** Плашки уже превратились в звёзды — не показываем. */
  hidden: boolean
  reducedMotion: boolean
  onSet: (id: string, patch: Partial<Criterion>) => void
  onRemove: (id: string) => void
  onDictate: () => void
}

const ROWS = 4

/** Облако плашек: критерии появляются вразнобой прямо во время речи. */
export function CriteriaTags({ criteria, collapsing, hidden, reducedMotion, onSet, onRemove, onDictate }: Props) {
  const rootRef = useRef<HTMLDivElement>(null)
  const [cols, setCols] = useState(2)
  const [height, setHeight] = useState(0)
  const assigned = useRef<{ cols: number; map: Map<string, number> }>({ cols: 2, map: new Map() })

  useEffect(() => {
    const el = rootRef.current
    if (!el) return
    const update = () => {
      setCols(el.clientWidth < 560 ? 2 : 3)
      setHeight(el.clientHeight)
    }
    const ro = new ResizeObserver(update)
    ro.observe(el)
    update()
    return () => ro.disconnect()
  }, [])

  const slots = buildSlots(cols, ROWS, height)
  if (assigned.current.cols !== cols) assigned.current = { cols, map: new Map() }
  const map = assigned.current.map
  const ids = new Set(criteria.map((c) => c.id))
  for (const id of [...map.keys()]) if (!ids.has(id)) map.delete(id)
  for (const c of criteria) {
    if (map.has(c.id)) continue
    const used = new Set(map.values())
    const free = slots.findIndex((_, i) => !used.has(i))
    map.set(c.id, free >= 0 ? free : map.size % slots.length)
  }

  const cellWidth = `calc(${100 / cols}% - 16px)`

  return (
    <div ref={rootRef} className={styles.root} role="list" aria-label="Критерии поиска" aria-live="polite" aria-relevant="additions">
      <AnimatePresence>
        {!hidden &&
          criteria.map((c) => {
            const slot = slots[map.get(c.id) ?? 0]
            const delay = reducedMotion ? 0 : ((hash(c.id) % 100) / 100) * 0.14
            return (
              <div
                key={c.id}
                role="listitem"
                className={styles.slot}
                style={{ left: `${slot.x}%`, top: `${slot.y}%`, maxWidth: cellWidth }}
              >
                <motion.div
                  initial={{ opacity: 0, scale: 0.9, y: reducedMotion ? 0 : 8 }}
                  animate={collapsing ? { opacity: 0, scale: 0.2, y: 0 } : { opacity: 1, scale: 1, y: 0 }}
                  exit={{ opacity: 0, scale: 0.9, transition: { duration: 0.15 } }}
                  transition={
                    collapsing
                      ? { duration: 0.2, ease: [0.65, 0, 0.35, 1] }
                      : { duration: reducedMotion ? 0.12 : 0.24, delay, ease: [0.34, 1.56, 0.64, 1] }
                  }
                >
                  <CriteriaTag criterion={c} onSet={onSet} onRemove={onRemove} onDictate={onDictate} />
                </motion.div>
              </div>
            )
          })}
      </AnimatePresence>
    </div>
  )
}
