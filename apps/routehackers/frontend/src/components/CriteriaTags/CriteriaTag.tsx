import type { Criterion } from '../../domain/types'
import { CriterionIcon } from '../Icons/CriterionIcon'
import { TagEditor } from './TagEditor'
import styles from './CriteriaTag.module.css'

const IMPORTANCE_TEXT: Record<Criterion['importance'], string> = {
  must: 'обязательное',
  wish: 'пожелание',
  assumed: 'значение по умолчанию',
}

interface Props {
  criterion: Criterion
  onSet: (id: string, patch: Partial<Criterion>) => void
  onRemove: (id: string) => void
  onDictate: () => void
  variant?: 'cloud' | 'compact'
}

/**
 * Критерий: залитый — обязательный, контурный — пожелание, пунктирный — значение по умолчанию.
 * Тап открывает окно правки (значения, голос, «Убрать»); × убирает сразу. Обе зоны ≥ 44 px.
 */
export function CriteriaTag({ criterion, onSet, onRemove, onDictate, variant = 'cloud' }: Props) {
  const { id, label, importance, hint, kind } = criterion
  // Гости и даты не отсекают отели, но заданное пользователем значение показываем залитым синим, как «обязательное».
  // Даты везде пунктиром, как значение по умолчанию: настоящих цен и наличия у демо нет.
  const visual = kind === 'dates' ? 'assumed' : (kind === 'guests' || kind === 'dates') && importance === 'wish' ? 'must' : importance
  return (
    <div className={`${styles.tag} ${styles[visual]} ${styles[variant]}`} data-criterion-id={id}>
      {variant === 'compact' && <i className={styles.dot} data-dot aria-hidden="true" />}
      <TagEditor criterion={criterion} onSet={(patch) => onSet(id, patch)} onRemove={() => onRemove(id)} onDictate={onDictate}>
        <button
          type="button"
          className={styles.label}
          aria-label={`${label}, ${IMPORTANCE_TEXT[importance]}${hint ? `, ${hint}` : ''}. Нажмите, чтобы подтвердить или изменить значение`}
        >
          <CriterionIcon kind={kind} />
          <span className={styles.text}>{label}</span>
        </button>
      </TagEditor>
      <button type="button" className={styles.remove} onClick={() => onRemove(id)} aria-label={`Убрать: ${label}`}>
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
          <path d="M2 2l8 8M10 2l-8 8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      </button>
    </div>
  )
}
