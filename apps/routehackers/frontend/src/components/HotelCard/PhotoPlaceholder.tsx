import styles from './HotelCard.module.css'

interface Props {
  id: string
  name: string
  variant: number
  /** Счётчик подборки поверх фото. */
  children?: React.ReactNode
}

/**
 * Заглавное фото отеля: реальных фото у нас нет, показываем заглушку с пометкой «иллюстрация» (R-24).
 * Размер контейнера фиксирован aspect-ratio, поэтому вёрстка не прыгает.
 */
export function PhotoPlaceholder({ name, variant, children }: Props) {
  return (
    <div className={`${styles.photo} ${styles[`photo${variant % 3}`]}`} role="img" aria-label={`Иллюстрация вместо фото отеля «${name}»`}>
      <img className={styles.photoImg} src={`${import.meta.env.BASE_URL}hotels/room-placeholder.svg`} alt="" aria-hidden="true" />
      {children}
    </div>
  )
}
