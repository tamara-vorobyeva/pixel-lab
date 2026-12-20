import * as ToggleGroup from '@radix-ui/react-toggle-group'
import { CardsIcon, ColumnsIcon } from '../Icons/ActionIcons'
import styles from './SearchResults.module.css'

export type ResultsView = 'cards' | 'columns'

/** Переключатель вида выдачи на десктопе: колода карточек или таблица (R-57). */
export function ViewToggle({ value, onChange }: { value: ResultsView; onChange: (v: ResultsView) => void }) {
  return (
    <ToggleGroup.Root
      type="single"
      className={styles.viewToggle}
      value={value}
      onValueChange={(v) => v && onChange(v as ResultsView)}
      aria-label="Вид выдачи"
    >
      <ToggleGroup.Item value="cards" className={styles.viewItem} aria-label="Карточки" title="Карточки"><CardsIcon /></ToggleGroup.Item>
      <ToggleGroup.Item value="columns" className={styles.viewItem} aria-label="Таблица" title="Таблица"><ColumnsIcon /></ToggleGroup.Item>
    </ToggleGroup.Root>
  )
}
