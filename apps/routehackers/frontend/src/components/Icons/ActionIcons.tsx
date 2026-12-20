/** Тонкие линейные иконки действий (одна толщина линии у сердечка и крестика). */
const common = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.5, strokeLinecap: 'round', strokeLinejoin: 'round' } as const

export function HeartIcon({ filled = false, size = 28 }: { filled?: boolean; size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" {...common} fill={filled ? 'currentColor' : 'none'} stroke={filled ? 'var(--c-success-ink)' : 'currentColor'} strokeWidth={1}>
      <path d="M12 20.5s-8-4.9-8-11A4.6 4.6 0 0 1 12 6.6 4.6 4.6 0 0 1 20 9.5c0 6.1-8 11-8 11z" />
    </svg>
  )
}

export function CloseIcon({ size = 18 }: { size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" {...common}>
      <path d="M5 5l14 14M19 5L5 19" />
    </svg>
  )
}

/** Карточки: одна карточка с «подборкой» за ней. */
export function CardsIcon({ size = 22 }: { size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" {...common}>
      <rect x="6" y="5" width="12" height="15" rx="2" />
      <path d="M9 3h6" />
    </svg>
  )
}

/** Колонки: три вертикальные колонки. */
export function ColumnsIcon({ size = 22 }: { size?: number }) {
  return (
    <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" {...common}>
      <rect x="3.5" y="5" width="4.5" height="14" rx="1" />
      <rect x="9.75" y="5" width="4.5" height="14" rx="1" />
      <rect x="16" y="5" width="4.5" height="14" rx="1" />
    </svg>
  )
}
