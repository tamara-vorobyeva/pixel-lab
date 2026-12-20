import * as ToggleGroup from '@radix-ui/react-toggle-group'
import type { Clarification } from '../../domain/types'
import styles from './ClarifyPrompt.module.css'

interface Props {
  clarifications: Clarification[]
  onAnswer: (id: Clarification['id'], value: number | string) => void
  onDismiss: (id: Clarification['id']) => void
}

/**
 * Уточнения (не больше 3) стоят на месте: таймеры их не сворачивают и поиск сами не запускают.
 * Ответить — тапом по варианту; «Пропустить» подставляет значение по умолчанию (оно видно пунктирной плашкой).
 * Поиск запускает салатовая стрелка у поля или долгое нажатие на кнопку голоса.
 */
export function ClarifyPrompt({ clarifications, onAnswer, onDismiss }: Props) {
  const pending = clarifications.filter((c) => c.answered === undefined)
  return (
    <div className={styles.wrap}>
      {pending.map((q) => (
        <section key={q.id} className={styles.card} aria-label={q.question}>
          <button type="button" className={styles.close} aria-label="Пропустить вопрос: подставлю значение по умолчанию" onClick={() => onDismiss(q.id)}>
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" /></svg>
          </button>
          <p className={styles.question}>{q.question}</p>
          <ToggleGroup.Root
            type="single"
            value=""
            onValueChange={(v) => {
              const opt = q.options.find((o) => String(o.value) === v)
              if (opt) onAnswer(q.id, opt.value)
            }}
            className={styles.options}
            aria-label={q.question}
          >
            {q.options.map((o) => (
              <ToggleGroup.Item key={String(o.value)} value={String(o.value)} className={styles.option}>
                {o.label}
              </ToggleGroup.Item>
            ))}
          </ToggleGroup.Root>
          <div className={styles.foot}>
            <p className={styles.hint}>Без ответа поставлю по умолчанию</p>
          </div>
        </section>
      ))}
    </div>
  )
}
