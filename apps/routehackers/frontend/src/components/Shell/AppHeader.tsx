import * as ToggleGroup from '@radix-ui/react-toggle-group'
import type { Persona } from '../../domain/types'
import { PERSONA_LABEL } from '../../services/ranking/personas'
import { IslandMark } from '../IslandSearchAnimation/IslandMark'
import styles from './AppHeader.module.css'

interface Props {
  persona: Persona
  onPersona: (p: Persona) => void
  /** Клик по логотипу: возврат на стартовую страницу. */
  onHome: () => void
  /** Кнопка «Сравнить» слева от названия; только на экране выдачи. */
  onCompare?: () => void
  compareCount?: number
  /** Экран выдачи: активна только выбранная персона, остальные недоступны. */
  locked?: boolean
}

const PERSONAS: Persona[] = ['business', 'family', 'solo']

/** Шапка: слева название, справа переключатель персон — только для демо. Входа в кабинет нет: учётных записей в задании нет. */
export function AppHeader({ persona, onPersona, onHome, onCompare, compareCount = 0, locked = false }: Props) {
  return (
    <header className={styles.header}>
      <div className={styles.brand}>
        {onCompare && (
          <button type="button" className={styles.compare} onClick={onCompare}>
            Сравнить{compareCount > 0 ? ` (${compareCount})` : ''}
          </button>
        )}
        <button type="button" className={styles.logo} onClick={onHome} aria-label="СО!звездие — на стартовую страницу">
          <span className={styles.mark}><IslandMark size={30} dots /></span>
          СО!звездие
        </button>
      </div>
      <div className={styles.persona}>
        <span id="persona-label" className={styles.personaLabel}>
          Демо-персона
        </span>
        <ToggleGroup.Root
          type="single"
          value={persona}
          onValueChange={(v) => v && onPersona(v as Persona)}
          aria-labelledby="persona-label"
          className={styles.group}
        >
          {PERSONAS.map((p) => (
            <ToggleGroup.Item key={p} value={p} className={styles.item} disabled={locked && p !== persona}>
              {PERSONA_LABEL[p]}
            </ToggleGroup.Item>
          ))}
        </ToggleGroup.Root>
      </div>
    </header>
  )
}
