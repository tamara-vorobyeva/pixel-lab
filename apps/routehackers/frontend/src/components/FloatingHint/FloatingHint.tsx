import { useRef, type ReactNode } from 'react'
import { motion } from 'motion/react'
import { useLongPress } from './useLongPress'
import styles from './FloatingHint.module.css'

interface Props {
  label: string
  onDismiss: () => void
  children: ReactNode
}

/** Слой, в котором подсказки всплывают поверх экрана. */
export function HintLayer({ children }: { children: ReactNode }) {
  return <div className={styles.layer}>{children}</div>
}

/**
 * Всплывающая подсказка: закрывается смахиванием (в сторону или вверх) или долгим нажатием.
 * Кнопка «×» — запасной путь для клавиатуры и скринридеров.
 */
export function FloatingHint({ label, onDismiss, children }: Props) {
  const lp = useLongPress(onDismiss)
  const dragged = useRef(false)
  return (
    <motion.section
      className={styles.hint}
      aria-label={label}
      initial={{ opacity: 0, y: -16, scale: 0.96 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: -24, transition: { duration: 0.15 } }}
      transition={{ duration: 0.24, ease: [0.2, 0.8, 0.2, 1] }}
      drag
      dragSnapToOrigin
      dragElastic={0.6}
      onDragStart={() => {
        dragged.current = true
        lp.cancel()
      }}
      // Свайп, начатый на кнопке варианта, не должен засчитываться как её нажатие.
      onClickCapture={(e) => {
        if (!dragged.current) return
        dragged.current = false
        e.stopPropagation()
        e.preventDefault()
      }}
      onDragEnd={(_, info) => {
        if (Math.abs(info.offset.x) > 90 || info.offset.y < -50 || Math.abs(info.velocity.x) > 600) onDismiss()
      }}
      {...lp.handlers}
      onPointerDown={(e) => {
        dragged.current = false
        lp.handlers.onPointerDown(e)
      }}
    >
      {children}
      <button type="button" className={styles.close} onClick={onDismiss} aria-label={`Закрыть: ${label}`}>
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
          <path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </button>
    </motion.section>
  )
}
