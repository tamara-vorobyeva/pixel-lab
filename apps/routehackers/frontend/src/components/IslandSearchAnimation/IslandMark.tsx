import { ISLAND_PATHS, ISLAND_POINTS } from './geometry'

/** Статичный силуэт острова: легенда критериев в шапке результатов и галерея состояний. */
export function IslandMark({ size = 44, label, dots = false }: { size?: number; label?: string; dots?: boolean }) {
  return (
    <svg
      width={size}
      height={size * 0.75}
      viewBox="-1.05 -0.8 2.1 1.6"
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      style={{ display: 'block', color: 'inherit' }}
    >
      {ISLAND_PATHS.map((path, k) => (
        <path
          key={k}
          d={path.map((ix, j) => `${j ? 'L' : 'M'}${ISLAND_POINTS[ix].x} ${ISLAND_POINTS[ix].y}`).join('')}
          fill="none"
          stroke="currentColor"
          strokeWidth={dots ? 0.035 : 0.05}
          opacity={dots ? 0.4 : 1}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      ))}
      {ISLAND_POINTS.map((p, i) => (false ? null : (
        <circle key={i} cx={p.x} cy={p.y} r={dots ? 0.055 : 0.06} fill="currentColor" />)
      ))}
    </svg>
  )
}
