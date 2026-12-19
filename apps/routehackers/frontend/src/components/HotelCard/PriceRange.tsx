import { formatRub } from '../../services/dates'
import styles from './HotelCard.module.css'

interface Props {
  from: number
  to: number
  discountPct?: number
}

/** Цена диапазоном и неярко: решение принимается по соответствию, а не по цене. */
export function PriceRange({ from, to, discountPct }: Props) {
  const k = discountPct ? 1 - discountPct / 100 : 1
  return (
    <div className={styles.price}>
      <span className={`${styles.priceRange} num`}>
        {formatRub(from * k)} – {formatRub(to * k)}
      </span>
      <span className={styles.priceNote}>за ночь</span>
      {discountPct ? <span className={styles.priceDiscount}>−{discountPct}%</span> : null}
      <span className={styles.demoChip}>Демо-данные</span>
    </div>
  )
}
