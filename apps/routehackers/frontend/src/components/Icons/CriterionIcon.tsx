import type { CriterionKind } from '../../domain/types'

/**
 * Иконки критериев: единый набор 24×24, линия 1.8, скругления, цвет — currentColor.
 * Ключ — ключ критерия из реестра характеристик или базовый; для неизвестного ключа рисуется нейтральная точка,
 * поэтому новая характеристика из реестра работает без правки кода.
 */
const quiet = <path d="M19.5 14.6A8 8 0 0 1 9.4 4.5a8 8 0 1 0 10.1 10.1z" />

const PATHS: Record<string, React.ReactNode> = {
  dates: (
    <>
      <rect x="4" y="5.5" width="16" height="14.5" rx="3" />
      <path d="M4 10h16M8.5 3.5v4M15.5 3.5v4" />
    </>
  ),
  guests: (
    <>
      <circle cx="12" cy="8.5" r="3.6" />
      <path d="M5 20c.6-3.6 3.4-5.6 7-5.6s6.4 2 7 5.6" />
    </>
  ),
  budget: (
    <>
      <rect x="3.5" y="6" width="17" height="13" rx="3" />
      <path d="M3.5 10h17" />
      <circle cx="16.2" cy="14.6" r="1.1" />
    </>
  ),
  accommodation_type: (
    <>
      <path d="M4 20V8l8-4 8 4v12" />
      <path d="M9 20v-5h6v5M9 10.5h.01M15 10.5h.01" />
    </>
  ),
  quiet_night: quiet,
  soundproofing: (
    <>
      {quiet}
      <path d="M4 4l16 16" />
    </>
  ),
  room_exposure: (
    <>
      <rect x="5" y="3.5" width="14" height="17" rx="2" />
      <path d="M12 3.5v17M5 12h14" />
    </>
  ),
  transit_frequency: (
    <>
      <rect x="6" y="3.5" width="12" height="13" rx="3" />
      <path d="M6 11h12M9 20l1.5-3.5M15 20l-1.5-3.5M9.5 13.8h.01M14.5 13.8h.01" />
    </>
  ),
  food_nearby: (
    <>
      <path d="M4 10h12v4a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5v-4z" />
      <path d="M16 11h1.5a2.5 2.5 0 0 1 0 5H16M8 3.5c-.8 1 .8 1.8 0 3M12 3.5c-.8 1 .8 1.8 0 3" />
    </>
  ),
  kids_infra_nearby: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M8.8 14.2c.8 1.2 1.9 1.8 3.2 1.8s2.4-.6 3.2-1.8" />
      <circle cx="9.3" cy="10" r="0.9" fill="currentColor" />
      <circle cx="14.7" cy="10" r="0.9" fill="currentColor" />
    </>
  ),
  business_nearby: (
    <>
      <rect x="3.5" y="7.5" width="17" height="12" rx="2.5" />
      <path d="M9 7.5V6a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 6v1.5M3.5 13h17" />
    </>
  ),
  green_nearby: (
    <>
      <path d="M5 19c0-8 5-13 14-14 0 9-5 14-13 14" />
      <path d="M5 19l8-8" />
    </>
  ),
}

const FALLBACK = <circle cx="12" cy="12" r="3.2" />

interface Props {
  kind: CriterionKind
  size?: number
}

export function CriterionIcon({ kind, size = 16 }: Props) {
  return (
    <span className="crit-icon" aria-hidden="true">
      <svg viewBox="0 0 24 24" width={size} height={size} aria-hidden="true" focusable="false" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
        {PATHS[kind] ?? FALLBACK}
      </svg>
    </span>
  )
}
