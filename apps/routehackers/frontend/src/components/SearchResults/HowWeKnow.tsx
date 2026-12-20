import { ruDate } from '../../api/mapping'
import type { HotelReport } from '../../api/types'
import { useReport } from '../../api/useReport'
import styles from './HowWeKnow.module.css'

/** Секция «Как мы это узнали» в окне «подробнее»: GET /api/hotels/{id}/report (R-59). Тексты шагов — как пришли. */
export function HowWeKnow({ hotelId }: { hotelId: string }) {
  const state = useReport(hotelId)
  return (
    <section className={styles.root} aria-labelledby="how-we-know">
      <h3 id="how-we-know" className={styles.title}>Как мы это узнали</h3>
      {state.status === 'loading' && <p className={styles.note} role="status">Загружаю…</p>}
      {state.status === 'error' && <p className={styles.note} role="alert">Не удалось загрузить отчёт. Закройте окно и откройте снова.</p>}
      {state.status === 'ok' && <Body report={state.report} />}
    </section>
  )
}

function Body({ report }: { report: HotelReport }) {
  const { characteristics, hotelier } = report
  const empty = characteristics.length === 0 && hotelier.steps.length === 0 && hotelier.questions.length === 0
  if (empty) return <p className={styles.note}>Для этого отеля данных о сборе нет.</p>
  return (
    <>
      {report.summary && <p className={styles.summary}>{report.summary}</p>}
      {characteristics.map((c) => (
        <div key={c.key} className={styles.block} data-report-key={c.key}>
          <h4 className={styles.sub}>{c.title}</h4>
          {c.steps.length > 0 && (
            <ul className={styles.steps}>
              {c.steps.map((s, i) => <li key={i}>{s}</li>)}
            </ul>
          )}
          {c.sources.length > 0 && (
            <>
              <p className={styles.meta}>Источники:</p>
              <ul className={styles.sources}>
                {c.sources.map((s) => (
                  <li key={s.id}>
                    {s.url ? <a className={styles.link} href={s.url} target="_blank" rel="noopener noreferrer">{s.name}</a> : <span className={styles.meta}>{s.name}</span>}
                  </li>
                ))}
              </ul>
            </>
          )}
          {(c.retrieved_at || c.valid_until) && (
            <p className={`${styles.meta} num`}>
              {c.retrieved_at && <>Получено: {ruDate(c.retrieved_at)}</>}
              {c.retrieved_at && c.valid_until && ' · '}
              {c.valid_until && <>Действительно до: {ruDate(c.valid_until)}</>}
            </p>
          )}
        </div>
      ))}
      <div className={styles.block} data-report="hotelier">
        <h4 className={styles.sub}>Отельер</h4>
        {hotelier.steps.length > 0 && (
          <ul className={styles.steps}>
            {hotelier.steps.map((s, i) => <li key={i}>{s}</li>)}
          </ul>
        )}
        {hotelier.questions.map((q, i) => {
          // Отельер отвечает на несколько вопросов одним текстом: повторяем ответ только при первом вопросе.
          const repeated = Boolean(q.answer_text) && hotelier.questions.findIndex((x) => x.answer_text === q.answer_text) < i
          return (
            <div key={`${q.key}-${i}`} className={styles.qa}>
              <p className={styles.meta}>Причина вопроса: {q.reason}</p>
              <p className={styles.q}>Вопрос: {q.question}</p>
              <p className={styles.a}>
                {repeated ? 'Ответ — в том же сообщении отельера, выше' : q.answer_text ? <>Ответ: {q.answer_text}</> : 'Ответа пока нет'}
                {q.answer_text && !repeated && q.simulated && <span className={styles.badge}>ответ имитирован</span>}
              </p>
            </div>
          )
        })}
      </div>
    </>
  )
}
