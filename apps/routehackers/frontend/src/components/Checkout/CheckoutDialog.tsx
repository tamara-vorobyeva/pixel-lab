import * as Dialog from '@radix-ui/react-dialog'
import type { ConciergeState } from '../../state/searchMachine'
import { formatRub } from '../../services/dates'
import styles from '../SearchResults/SearchResults.module.css'

interface Props {
  state: ConciergeState
  hotelName: string
  onConfirm: () => void
  onClose: () => void
}

/** Оплата-заглушка: проверяем цену перед списанием; при изменении честно спрашиваем (один раз за демо). */
export function CheckoutDialog({ state, hotelName, onConfirm, onClose }: Props) {
  const co = state.checkout
  return (
    <Dialog.Root open={co !== null} onOpenChange={(o) => !o && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className={styles.overlay} />
        <Dialog.Content className={styles.dialog}>
          <Dialog.Title>Оплата «{hotelName}»</Dialog.Title>
          <Dialog.Description className={styles.dialogNote}>Демо: ничего не списывается.</Dialog.Description>
          {co?.step === 'verifying' && <p role="status">Проверяю актуальную цену и наличие…</p>}
          {co?.step === 'priceChanged' && (
            <>
              <p role="alert">Цена изменилась: было <span className="num">{formatRub(co.oldPrice)}</span>, стало <strong className="num">{formatRub(co.newPrice)}</strong>.</p>
              <button type="button" className={styles.primary} onClick={onConfirm}>Принять новую цену</button>
              <button type="button" className={styles.small} onClick={onClose}>Вернуться к вариантам</button>
            </>
          )}
          {co?.step === 'done' && (
            <>
              <p role="status">Готово. Бронь оформлена на <strong className="num">{formatRub(co.newPrice)}</strong>; чек для бухгалтерии придёт на почту (демо).</p>
              <button type="button" className={styles.primary} onClick={onClose}>Закрыть</button>
            </>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
