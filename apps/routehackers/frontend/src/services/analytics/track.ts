/**
 * События для проверки гипотезы («проще принять решение и меньше сожалеть»).
 * Сейчас пишутся в консоль и в память. TODO(api): отправка в аналитику Островка.
 */
export type AnalyticsEvent =
  | 'query_submitted'
  | 'tag_edited'
  | 'clarify_answered'
  | 'clarify_dismissed'
  | 'tag_removed_longpress'
  | 'hint_dismissed'
  | 'collection_nav'
  | 'search_skipped'
  | 'card_swiped_left'
  | 'card_favorited'
  | 'card_opened'
  | 'slider_changed'
  | 'dates_shifted'
  | 'checkout_started'
  | 'time_to_decision'
  | 'relax_applied'
  | 'conflict_resolved'

export interface LoggedEvent {
  event: AnalyticsEvent
  at: number
  payload?: Record<string, string | number | boolean>
}

const log: LoggedEvent[] = []

export function track(event: AnalyticsEvent, payload?: LoggedEvent['payload']): void {
  log.push({ event, at: Date.now(), payload })
  console.info('[analytics]', event, payload ?? '')
}

export function getEventLog(): readonly LoggedEvent[] {
  return log
}
