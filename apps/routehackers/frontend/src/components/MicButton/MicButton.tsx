import { useEffect, useMemo, useRef } from 'react'
import { project } from '../IslandSearchAnimation/geometry'
import { buildGlobeDots } from '../IslandSearchAnimation/land'
import { useLongPress } from '../FloatingHint/useLongPress'
import styles from './MicButton.module.css'

interface Props {
  listening: boolean
  onToggle: () => void
  label: string
  describedBy?: string
  /** Всплывающая подсказка при наведении курсора. */
  tooltip?: string
  disabled?: boolean
  /** lg — главная кнопка стартового экрана; sm — спокойная версия для экрана подборки. */
  size?: 'lg' | 'md' | 'sm'
  /** Долгое нажатие. Вернуть false — действия нет, нажатие остаётся обычным кликом. */
  onLongPress?: () => void | boolean
}

const TAU = Math.PI * 2
const SPIN_DEG_PER_S = 42

/**
 * Кнопка голоса: нажали — говорите, нажали ещё раз — закончили, удержали — отправить запрос.
 * В покое — вращающийся сине-зелёный глобус (континенты сменяются по мере вращения);
 * при записи — переливающийся шар с микрофоном и пульсирующим кольцом.
 */
export function MicButton({ listening, onToggle, label, describedBy, tooltip, disabled, size = 'lg', onLongPress }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  // На маленьком шаре точек меньше и они мельче: иначе они сливаются в сплошные зелёные пятна, а не в россыпь, как на большом.
  const dots = useMemo(() => buildGlobeDots(size === 'sm' ? 420 : size === 'md' ? 800 : 1400), [size])
  const longPress = useLongPress(() => onLongPress?.(), 1100)

  useEffect(() => {
    if (listening) return
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return
    const css = getComputedStyle(document.documentElement)
    const teal = css.getPropertyValue('--c-teal').trim()
    const blue = css.getPropertyValue('--c-blue').trim()
    const deep = css.getPropertyValue('--c-sky-deep').trim()
    const lime = css.getPropertyValue('--c-lime').trim()
    const px = canvas.clientWidth
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    canvas.width = px * dpr
    canvas.height = px * dpr
    ctx.scale(dpr, dpr)
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const c = px / 2
    const R = c - 1
    const dotScale = Math.max(0.5, px / 132)

    const draw = (rot: number, tilt: number) => {
      ctx.clearRect(0, 0, px, px)
      const sea = ctx.createRadialGradient(c - R * 0.35, c - R * 0.45, R * 0.1, c, c, R)
      sea.addColorStop(0, teal)
      sea.addColorStop(0.6, blue)
      sea.addColorStop(1, deep)
      ctx.fillStyle = sea
      ctx.beginPath()
      ctx.arc(c, c, R, 0, TAU)
      ctx.fill()
      ctx.fillStyle = lime
      for (const d of dots) {
        const p = project(d.lat, d.lon, rot, tilt)
        if (p.z <= 0) continue
        ctx.globalAlpha = 0.3 + 0.7 * p.z
        ctx.beginPath()
        ctx.arc(c + p.x * R * 0.96, c - p.y * R * 0.96, (0.9 + 1.3 * p.z) * dotScale, 0, TAU)
        ctx.fill()
      }
      ctx.globalAlpha = 1
    }

    if (reduced) {
      draw(40, 20)
      return
    }
    let raf = 0
    let last = performance.now()
    let rot = 40
    const loop = (now: number) => {
      rot += (SPIN_DEG_PER_S * Math.min(50, now - last)) / 1000
      last = now
      draw(rot, 18 + 6 * Math.sin(now / 1400))
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [listening, dots, size])

  return (
    <button
      type="button"
      className={`${styles.btn} ${size !== 'lg' ? styles.sm : ''} ${size === 'md' ? styles.md : ''} ${listening ? styles.on : ''}`}
      aria-pressed={listening}
      aria-label={label}
      title={tooltip ?? 'Нажмите и говорите · Длинное нажатие - начать поиск'}
      aria-describedby={describedBy}
      disabled={disabled}
      {...longPress.handlers}
      onClick={() => {
        if (longPress.consumed()) return
        onToggle()
      }}
      onContextMenu={(e) => e.preventDefault()}
    >
      <span className={styles.glow} aria-hidden="true" />
      <span className={styles.face}>
        {listening ? (
          <>
            <span className={styles.sheen} aria-hidden="true" />
            <span className={styles.sheen2} aria-hidden="true" />
            <svg className={styles.icon} viewBox="0 0 24 24" width={size === 'sm' ? 24 : size === 'md' ? 34 : 44} height={size === 'sm' ? 24 : size === 'md' ? 34 : 44} aria-hidden="true">
              <rect x="9" y="3" width="6" height="12" rx="3" fill="currentColor" />
              <path d="M5 11a7 7 0 0 0 14 0M12 18v3" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            </svg>
          </>
        ) : (
          <canvas ref={canvasRef} className={styles.globe} aria-hidden="true" />
        )}
      </span>
      <span className={styles.ring} aria-hidden="true" />
      {listening && (
        <span className={styles.stop} aria-hidden="true">
          <span />
        </span>
      )}
    </button>
  )
}
