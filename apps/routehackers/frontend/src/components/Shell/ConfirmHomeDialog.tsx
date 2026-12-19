import * as Dialog from '@radix-ui/react-dialog'
import styles from './ConfirmHomeDialog.module.css'

interface Props {
  open: boolean
  onConfirm: () => void
  onCancel: () => void
}

/** Кнопка «Назад» браузера ведёт на главную: предупреждаем, что запрос и плашки сбросятся. */
export function ConfirmHomeDialog({ open, onConfirm, onCancel }: Props) {
  return (
    <Dialog.Root open={open} onOpenChange={(o) => !o && onCancel()}>
      <Dialog.Portal>
        <Dialog.Overlay className={styles.overlay} />
        <Dialog.Content className={styles.dialog}>
          <Dialog.Title className={styles.title}>Внимание</Dialog.Title>
          <Dialog.Description className={styles.text}>
            Вы, действительно, хотите вернуться на главную страницу? Ваш поиск сбросится.
          </Dialog.Description>
          <div className={styles.actions}>
            <button type="button" className={styles.btn} onClick={onCancel}>Отменить</button>
            <button type="button" className={styles.btn} onClick={onConfirm}>Подтвердить действие</button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
