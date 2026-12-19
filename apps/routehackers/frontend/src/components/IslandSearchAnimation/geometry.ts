export interface Pt {
  x: number
  y: number
}

/** Точка назначения на шаре (Казань): шар останавливается, повернувшись к ней. */
export const DEST = { lat: 55.8, lon: 49.1 }

export const TAU = Math.PI * 2
export const rad = (d: number) => (d * Math.PI) / 180

/**
 * Силуэт острова с пальмой: 20 опорных точек в координатах [-1..1].
 * Ground 0–6, ствол 3→9, кроны 9→{10,11},{12,13},{14,15},{16,17}, линия воды 18–19.
 */
export const ISLAND_POINTS: Pt[] = [
  { x: -0.92, y: 0.52 },
  { x: -0.62, y: 0.4 },
  { x: -0.3, y: 0.33 },
  { x: 0.02, y: 0.31 },
  { x: 0.34, y: 0.35 },
  { x: 0.64, y: 0.43 },
  { x: 0.92, y: 0.54 },
  { x: 0.07, y: 0.06 },
  { x: 0.12, y: -0.14 },
  { x: 0.17, y: -0.36 },
  { x: -0.02, y: -0.6 },
  { x: -0.34, y: -0.52 },
  { x: 0.36, y: -0.66 },
  { x: 0.66, y: -0.52 },
  { x: -0.04, y: -0.3 },
  { x: -0.24, y: -0.12 },
  { x: 0.4, y: -0.28 },
  { x: 0.6, y: -0.08 },
  { x: -0.55, y: 0.62 },
  { x: 0.55, y: 0.62 },
]

export const ISLAND_PATHS: number[][] = [
  [0, 1, 2, 3, 4, 5, 6],
  [3, 7, 8, 9],
  [9, 10, 11],
  [9, 12, 13],
  [9, 14, 15],
  [9, 16, 17],
  [18, 19],
]

/** Какие точки острова занимают «звёзды»-критерии (остальные дозажигаются тусклее). */
export const STAR_ORDER = [9, 3, 12, 5, 1, 16, 11, 14, 6, 0, 13, 17]

export interface Projected {
  x: number
  y: number
  z: number
}

/** Ортографическая проекция. y — на север (вверх), z > 0 — лицевая полусфера. */
export function project(lat: number, lon: number, rot: number, tilt: number): Projected {
  const phi = rad(lat)
  const lam = rad(lon - rot)
  const phi0 = rad(tilt)
  const cosc = Math.sin(phi0) * Math.sin(phi) + Math.cos(phi0) * Math.cos(phi) * Math.cos(lam)
  return {
    x: Math.cos(phi) * Math.sin(lam),
    y: Math.cos(phi0) * Math.sin(phi) - Math.sin(phi0) * Math.cos(phi) * Math.cos(lam),
    z: cosc,
  }
}

export const clamp01 = (n: number) => Math.max(0, Math.min(1, n))
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t
export const easeOut = (t: number) => 1 - Math.pow(1 - t, 3)
export const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2)

/** Меридианы (каждые 45°) и параллели (−60…60) для тонкой сетки. */
export const GRATICULE: Array<Array<{ lat: number; lon: number }>> = (() => {
  const lines: Array<Array<{ lat: number; lon: number }>> = []
  for (let lon = 0; lon < 360; lon += 45) {
    const pts = []
    for (let lat = -90; lat <= 90; lat += 6) pts.push({ lat, lon })
    lines.push(pts)
  }
  for (const lat of [-60, -30, 0, 30, 60]) {
    const pts = []
    for (let lon = 0; lon <= 360; lon += 6) pts.push({ lat, lon })
    lines.push(pts)
  }
  return lines
})()
