import { useCallback, useRef, type PointerEvent } from 'react'

/** Долгое нажатие (по умолчанию 600 мс). Сдвиг пальца больше 8 px отменяет — это уже жест, а не нажатие. */
export function useLongPress(onLong: () => void | boolean, ms = 600) {
  const timer = useRef<number | undefined>(undefined)
  const start = useRef<{ x: number; y: number } | null>(null)
  const fired = useRef(false)
  const cb = useRef(onLong)
  cb.current = onLong

  const cancel = useCallback(() => {
    window.clearTimeout(timer.current)
    timer.current = undefined
    start.current = null
  }, [])

  const handlers = {
    onPointerDown: (e: PointerEvent<HTMLElement>) => {
      fired.current = false
      start.current = { x: e.clientX, y: e.clientY }
      window.clearTimeout(timer.current)
      timer.current = window.setTimeout(() => {
        fired.current = true
        navigator.vibrate?.(15)
        // false — действия нет: нажатие остаётся обычным кликом.
        if (cb.current() === false) fired.current = false
      }, ms)
    },
    onPointerMove: (e: PointerEvent<HTMLElement>) => {
      if (start.current && Math.hypot(e.clientX - start.current.x, e.clientY - start.current.y) > 8) cancel()
    },
    onPointerUp: cancel,
    onPointerLeave: cancel,
    onPointerCancel: cancel,
  }

  /** Вызывать в onClick: true — клик «съеден» долгим нажатием. */
  const consumed = () => {
    if (!fired.current) return false
    fired.current = false
    return true
  }

  return { handlers, cancel, consumed }
}
