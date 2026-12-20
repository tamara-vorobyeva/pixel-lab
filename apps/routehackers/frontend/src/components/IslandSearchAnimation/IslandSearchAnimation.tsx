import { useEffect, useMemo, useRef } from 'react'
import type { AnimPhase, Criterion } from '../../domain/types'
import styles from './IslandSearchAnimation.module.css'
import { DEST, GRATICULE, ISLAND_PATHS, ISLAND_POINTS, STAR_ORDER, TAU, clamp01, easeInOut, easeOut, lerp, project, rad, type Pt } from './geometry'
import { buildGlobeDots } from './land'

/**
 * ТОЛЬКО визуал. Знает про фазу и список критериев, но не про то, как получены результаты.
 * Фазы: gather (плашки → точки → шар) → spin (вращение) → settle (остановка и остров) → dock (в шапку).
 * Шар — 2D SVG (ортографическая проекция), без WebGL. Анимируются позиции и прозрачность.
 * Тайминги читаются из tokens.css (--seq-*), чтобы токены оставались единственным источником.
 */
export interface IslandSearchAnimationProps {
  phase: AnimPhase
  criteria: Criterion[]
  /** Центры плашек в координатах контейнера: отсюда стартуют точки. */
  origins: Record<string, Pt>
  /** 0..1 — отражается в скорости вращения. */
  progress: number
  reducedMotion: boolean
  onPhaseEnd: (phase: AnimPhase) => void
}

const MAX_STARS = 12
const ISLAND_N = ISLAND_POINTS.length
const ORBIT_SPEED = 0.0005

function readMs(name: string, fallback: number): number {
  // Браузер может нормализовать «200ms» в «0.2s», поэтому единицы разбираем явно.
  const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  const v = parseFloat(raw)
  if (!Number.isFinite(v)) return fallback
  return /ms$/.test(raw) ? v : /s$/.test(raw) ? v * 1000 : v
}

interface Timing {
  collapse: number
  travel: number
  jitter: number
  settle: number
  turn: number
  dock: number
}

const readTiming = (): Timing => ({
  collapse: readMs('--seq-collapse', 200),
  travel: readMs('--seq-travel', 700),
  jitter: readMs('--seq-travel-jit', 180),
  settle: readMs('--seq-globe-settle', 600),
  turn: readMs('--seq-globe-turn', 6000),
  dock: readMs('--seq-island-hold', 1500),
})

/** Стартовые позиции «дозажигаемых» точек внутри диска шара. */
const EXTRA_SEEDS: Pt[] = Array.from({ length: ISLAND_N }, (_, i) => {
  const a = i * 2.399963
  const r = Math.sqrt((i + 0.5) / ISLAND_N)
  return { x: Math.cos(a) * r, y: Math.sin(a) * r }
})

interface SettleState {
  rot0: number
  tilt0: number
  delta: number
  rotDur: number
  captured: boolean
  starFrom: Pt[]
  extraFrom: Pt[]
}

interface Sim {
  rot: number
  tilt: number
  orbit: number
  omega: number
  t0: number
  last: number
  fired: boolean
  settle: SettleState | null
}

type SvgRefs<T extends SVGElement> = { current: Array<T | null> }

function lineD(pts: Array<{ lat: number; lon: number }>, rot: number, tilt: number, cx: number, cy: number, R: number): string {
  let d = ''
  let pen = false
  for (const p of pts) {
    const q = project(p.lat, p.lon, rot, tilt)
    if (q.z > 0) {
      d += `${pen ? 'L' : 'M'}${(cx + R * q.x).toFixed(1)} ${(cy - R * q.y).toFixed(1)}`
      pen = true
    } else pen = false
  }
  return d
}

function setCircle(el: SVGCircleElement | null, x: number, y: number, r: number, alpha: number) {
  if (!el) return
  el.setAttribute('cx', x.toFixed(1))
  el.setAttribute('cy', y.toFixed(1))
  el.setAttribute('r', r.toFixed(2))
  el.setAttribute('opacity', alpha.toFixed(2))
}

const hide = (list: SvgRefs<SVGCircleElement>, from = 0) => {
  for (let i = from; i < list.current.length; i++) list.current[i]?.setAttribute('opacity', '0')
}

export function IslandSearchAnimation({
  phase,
  criteria,
  origins,
  progress,
  reducedMotion,
  onPhaseEnd,
}: IslandSearchAnimationProps) {
  const dots = useMemo(() => buildGlobeDots(), [])
  const stars = useMemo(() => criteria.slice(0, MAX_STARS), [criteria])
  const starIdx = useMemo(() => STAR_ORDER.slice(0, stars.length), [stars.length])
  const extraIdx = useMemo(
    () => Array.from({ length: ISLAND_N }, (_, i) => i).filter((i) => !starIdx.includes(i)),
    [starIdx],
  )

  const rootRef = useRef<HTMLDivElement>(null)
  const land = useRef<Array<SVGCircleElement | null>>([])
  const grat = useRef<Array<SVGPathElement | null>>([])
  const lines = useRef<Array<SVGPathElement | null>>([])
  const outline = useRef<SVGCircleElement>(null)
  const ring = useRef<SVGCircleElement>(null)
  const starCore = useRef<Array<SVGCircleElement | null>>([])
  const starHalo = useRef<Array<SVGCircleElement | null>>([])
  const exCore = useRef<Array<SVGCircleElement | null>>([])
  const exHalo = useRef<Array<SVGCircleElement | null>>([])
  const box = useRef({ w: 0, h: 0 })
  const timing = useRef<Timing | null>(null)
  const sim = useRef<Sim>({ rot: DEST.lon - 200, tilt: 18, orbit: 0, omega: 0, t0: 0, last: 0, fired: false, settle: null })

  const live = useRef({ phase, stars, origins, progress, reducedMotion, onPhaseEnd, starIdx, extraIdx, dots })
  live.current = { phase, stars, origins, progress, reducedMotion, onPhaseEnd, starIdx, extraIdx, dots }

  const draw = (now: number) => {
    const L = live.current
    const s = sim.current
    const tm = timing.current
    const { w, h } = box.current
    if (!tm || !w || !h) return
    const cx = w / 2
    const cy = h / 2
    const R = Math.min(190, Math.min(w, h) * 0.34)
    const dt = Math.min(50, Math.max(0, now - s.last))
    s.last = now
    const t = now - s.t0
    const n = L.stars.length
    const phaseNow = L.phase
    const baseOmega = 360 / tm.turn
    const sIsl = R * 0.62

    const ringPos = (i: number): Pt => {
      const a = s.orbit + (i / Math.max(1, n)) * TAU
      return { x: cx + R * 1.3 * Math.cos(a), y: cy + R * 1.3 * Math.sin(a) }
    }
    const islandPos = (idx: number, dockA: number): Pt => {
      const p = ISLAND_POINTS[idx]
      const fx = cx + sIsl * p.x
      const fy = cy + sIsl * p.y
      return dockA <= 0 ? { x: fx, y: fy } : { x: lerp(fx, w / 2 + 12 * p.x, dockA), y: lerp(fy, 26 + 12 * p.y, dockA) }
    }

    let dimK = 1
    let gratA = 1
    let dockA = 0
    let lineProg = 0
    let ringA = 0
    let starAlpha = 1
    let extraAlpha = 0
    let twinkle = true
    let reveal: (d: number) => number = () => 1
    let starPos: Pt[] = []
    let extraPos: Pt[] = []

    if (L.reducedMotion) {
      s.rot = DEST.lon
      s.tilt = DEST.lat
      dimK = phaseNow === 'dock' ? 0 : 0.25
      gratA = phaseNow === 'dock' ? 0 : 1
      dockA = phaseNow === 'dock' ? 1 : 0
      starPos = L.starIdx.map((ix) => islandPos(ix, dockA))
      extraPos = L.extraIdx.map((ix) => islandPos(ix, dockA))
      extraAlpha = 0.55
      lineProg = 1
      twinkle = false
    } else if (phaseNow === 'gather') {
      const total = tm.collapse + tm.travel + tm.jitter
      s.omega += (baseOmega * 0.5 - s.omega) * Math.min(1, dt / 250)
      s.rot += s.omega * dt
      s.orbit += ORBIT_SPEED * dt
      reveal = (d) => easeOut(clamp01((t - tm.collapse * 0.5 - d * tm.travel * 0.5) / (tm.travel * 0.6)))
      gratA = easeOut(clamp01((t - tm.collapse) / 500))
      starAlpha = clamp01(t / 120)
      starPos = L.stars.map((c, i) => {
        const o = L.origins[c.id] ?? { x: cx, y: h }
        const stag = (i / Math.max(1, n - 1)) * tm.jitter
        const k = easeInOut(clamp01((t - tm.collapse - stag) / tm.travel))
        const r = ringPos(i)
        return { x: lerp(o.x, r.x, k), y: lerp(o.y, r.y, k) }
      })
      if (t >= total && !s.fired) {
        s.fired = true
        L.onPhaseEnd('gather')
      }
    } else if (phaseNow === 'spin') {
      s.omega += (baseOmega * (1 + 2 * clamp01(L.progress)) - s.omega) * Math.min(1, dt / 250)
      s.rot += s.omega * dt
      s.orbit += ORBIT_SPEED * dt
      starPos = L.stars.map((_, i) => ringPos(i))
    } else if (phaseNow === 'settle' && s.settle) {
      const st = s.settle
      if (t < st.rotDur) {
        const e = easeOut(t / st.rotDur)
        s.rot = st.rot0 + st.delta * e
        s.tilt = lerp(st.tilt0, DEST.lat, e)
        s.orbit += ORBIT_SPEED * dt * (1 - e)
        starPos = L.stars.map((_, i) => ringPos(i))
        ringA = e
      } else {
        s.rot = st.rot0 + st.delta
        s.tilt = DEST.lat
        if (!st.captured) {
          st.captured = true
          st.starFrom = L.stars.map((_, i) => ringPos(i))
          st.extraFrom = L.extraIdx.map((_, j) => ({ x: cx + R * 0.75 * EXTRA_SEEDS[j].x, y: cy + R * 0.75 * EXTRA_SEEDS[j].y }))
        }
        const asm = tm.travel
        const ta = t - st.rotDur
        const a = clamp01(ta / asm)
        const kOf = (i: number, count: number) =>
          easeInOut(clamp01((ta - (i / Math.max(1, count - 1)) * tm.jitter) / (asm - tm.jitter)))
        starPos = L.starIdx.map((ix, i) => {
          const f = st.starFrom[i]
          const to = islandPos(ix, 0)
          const k = kOf(i, n)
          return { x: lerp(f.x, to.x, k), y: lerp(f.y, to.y, k) }
        })
        extraPos = L.extraIdx.map((ix, j) => {
          const f = st.extraFrom[j]
          const to = islandPos(ix, 0)
          const k = kOf(j, L.extraIdx.length)
          return { x: lerp(f.x, to.x, k), y: lerp(f.y, to.y, k) }
        })
        extraAlpha = 0.55 * easeOut(clamp01(a * 3))
        dimK = lerp(1, 0.25, easeOut(a))
        lineProg = clamp01((a - 0.4) / 0.6)
        ringA = 1 - clamp01(a * 2)
        if (ta >= asm && !s.fired) {
          s.fired = true
          L.onPhaseEnd('settle')
        }
      }
      twinkle = t < st.rotDur
    } else if (phaseNow === 'dock') {
      const a = easeInOut(clamp01(t / tm.dock))
      dockA = a
      dimK = lerp(0.25, 0, a)
      gratA = 1 - a
      lineProg = 1
      extraAlpha = 0.55
      twinkle = false
      starPos = L.starIdx.map((ix) => islandPos(ix, a))
      extraPos = L.extraIdx.map((ix) => islandPos(ix, a))
      if (t >= tm.dock && !s.fired) {
        s.fired = true
        L.onPhaseEnd('dock')
      }
    }

    /* ---- Сетка и контур ---- */
    GRATICULE.forEach((pts, i) => {
      const el = grat.current[i]
      if (!el) return
      el.setAttribute('d', lineD(pts, s.rot, s.tilt, cx, cy, R))
      el.style.opacity = gratA.toFixed(2)
    })
    if (outline.current) {
      outline.current.setAttribute('cx', cx.toFixed(1))
      outline.current.setAttribute('cy', cy.toFixed(1))
      outline.current.setAttribute('r', R.toFixed(1))
      outline.current.style.opacity = gratA.toFixed(2)
    }

    /* ---- Точки суши ---- */
    const rBase = Math.max(1.1, R * 0.0095)
    const sinT = Math.sin(rad(s.tilt))
    const cosT = Math.cos(rad(s.tilt))
    const speedMul = 1 + 3 * clamp01(L.progress)
    for (let i = 0; i < L.dots.length; i++) {
      const el = land.current[i]
      if (!el) continue
      const d = L.dots[i]
      const lam = rad(d.lon - s.rot)
      const cl = Math.cos(lam)
      const z = sinT * d.sinLat + cosT * d.cosLat * cl
      if (z <= 0) {
        el.setAttribute('opacity', '0')
        continue
      }
      const x = d.cosLat * Math.sin(lam)
      const y = cosT * d.sinLat - sinT * d.cosLat * cl
      const tw = twinkle ? 0.62 + 0.38 * Math.sin(now * 0.0035 * speedMul + d.seed * 40) : 1
      const a = reveal(Math.hypot(x, y)) * dimK * tw * clamp01(z * 2.5)
      setCircle(el, cx + R * x, cy - R * y, rBase * (0.6 + 0.7 * z), a)
    }

    /* ---- Кольцо точки назначения ---- */
    if (ring.current) {
      const dp = project(DEST.lat, DEST.lon, s.rot, s.tilt)
      setCircle(ring.current, cx + R * dp.x, cy - R * dp.y, R * 0.07 * (1 + 0.35 * Math.sin(now * 0.012)), dp.z > 0 ? ringA : 0)
    }

    /* ---- Звёзды-критерии и дозажигаемые точки ---- */
    const starR = Math.max(2.6, R * 0.026)
    L.stars.forEach((_, i) => {
      const p = starPos[i]
      if (!p) {
        starCore.current[i]?.setAttribute('opacity', '0')
        starHalo.current[i]?.setAttribute('opacity', '0')
        return
      }
      const a = starAlpha * (twinkle ? 0.65 + 0.35 * Math.sin(now * 0.006 + i * 1.7) : 1)
      setCircle(starHalo.current[i], p.x, p.y, starR * 3, a * 0.55)
      setCircle(starCore.current[i], p.x, p.y, starR, a)
    })
    L.extraIdx.forEach((_, j) => {
      const p = extraPos[j]
      if (!p) {
        exCore.current[j]?.setAttribute('opacity', '0')
        exHalo.current[j]?.setAttribute('opacity', '0')
        return
      }
      setCircle(exHalo.current[j], p.x, p.y, starR * 2.4, extraAlpha * 0.5)
      setCircle(exCore.current[j], p.x, p.y, starR * 0.8, extraAlpha)
    })

    /* ---- Линии созвездия ---- */
    ISLAND_PATHS.forEach((path, k) => {
      const el = lines.current[k]
      if (!el) return
      el.setAttribute(
        'd',
        path
          .map((ix, j) => {
            const p = islandPos(ix, dockA)
            return `${j ? 'L' : 'M'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`
          })
          .join(''),
      )
      el.setAttribute('stroke-dashoffset', String(1 - lineProg))
    })
  }
  const drawRef = useRef(draw)
  drawRef.current = draw

  /* Размер контейнера. */
  useEffect(() => {
    const el = rootRef.current
    if (!el) return
    const measure = () => {
      const r = el.getBoundingClientRect()
      box.current = { w: r.width, h: r.height }
      if (live.current.reducedMotion && live.current.phase !== 'idle') drawRef.current(performance.now())
    }
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    measure()
    return () => ro.disconnect()
  }, [])

  /* Запуск фазы. */
  useEffect(() => {
    if (phase === 'idle') {
      hide(land)
      hide(starCore)
      hide(starHalo)
      hide(exCore)
      hide(exHalo)
      return
    }
    if (!timing.current) timing.current = readTiming()
    const tm = timing.current
    const s = sim.current
    const start = performance.now()
    s.t0 = start
    s.last = start
    s.fired = false
    if (phase === 'gather') {
      s.rot = DEST.lon - 200
      s.tilt = 18
      s.omega = 0
      s.orbit = 0
      s.settle = null
    }
    if (phase === 'settle') {
      const delta = (((DEST.lon - s.rot) % 360) + 360) % 360
      s.settle = {
        rot0: s.rot,
        tilt0: s.tilt,
        delta,
        rotDur: tm.settle + (delta / 360) * tm.settle,
        captured: false,
        starFrom: [],
        extraFrom: [],
      }
    }
    if (reducedMotion) {
      drawRef.current(start)
      const timer =
        phase === 'settle'
          ? setTimeout(() => live.current.onPhaseEnd('settle'), 0)
          : phase === 'dock'
            ? setTimeout(() => live.current.onPhaseEnd('dock'), tm.dock)
            : undefined
      return () => {
        if (timer) clearTimeout(timer)
      }
    }
    let raf = 0
    const loop = (ts: number) => {
      drawRef.current(ts)
      raf = requestAnimationFrame(loop)
    }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [phase, reducedMotion])

  return (
    <div ref={rootRef} className={styles.root} aria-hidden="true">
      <svg className={`${styles.svg} ${phase === 'idle' ? styles.hidden : ''}`}>
        <g className={styles.graticule}>
          {GRATICULE.map((_, i) => (
            <path key={i} ref={(el) => { grat.current[i] = el }} />
          ))}
        </g>
        <circle ref={outline} className={styles.outline} />
        <g className={styles.land}>
          {dots.map((_, i) => (
            <circle key={i} ref={(el) => { land.current[i] = el }} r={1.4} opacity={0} />
          ))}
        </g>
        <circle ref={ring} className={styles.destRing} opacity={0} />
        <g className={styles.lines}>
          {ISLAND_PATHS.map((_, k) => (
            <path key={k} ref={(el) => { lines.current[k] = el }} pathLength={1} strokeDasharray={1} strokeDashoffset={1} />
          ))}
        </g>
        <g>
          {extraIdx.map((ix, j) => (
            <g key={ix}>
              <circle ref={(el) => { exHalo.current[j] = el }} className={styles.halo} r={4} opacity={0} />
              <circle ref={(el) => { exCore.current[j] = el }} className={styles.extraCore} r={2} opacity={0} />
            </g>
          ))}
        </g>
        <g>
          {stars.map((c, i) => (
            <g key={c.id}>
              <circle ref={(el) => { starHalo.current[i] = el }} className={styles.halo} r={8} opacity={0} />
              <circle ref={(el) => { starCore.current[i] = el }} className={styles.core} r={3} opacity={0} />
            </g>
          ))}
        </g>
      </svg>
    </div>
  )
}
