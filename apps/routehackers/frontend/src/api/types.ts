// Типы ответов API по docs/02-architecture/search-api-contract.md. Здесь нет логики: только форма JSON.

export type ApiImportance = 'required' | 'preferred' | 'default'
export type ApiStatus = 'confirmed' | 'inferred' | 'unknown' | 'conflict'

export interface ApiCriterion {
  key: string
  value: unknown
  importance: ApiImportance
  source_text: string
}

export interface Ref {
  hotel_id: string
  key: string
  scope_ref: string | null
  source: string | null
  retrieved_at: string
  method?: string
  valid_until?: string
  confidence_word?: string | null
  confidence_basis?: string
}

export interface ExplanationLine {
  key: string
  status: ApiStatus | 'demo'
  text: string
  ref: Ref[]
}

export interface Column {
  key: string
  title: string
  status: ApiStatus
  value_text: string
  confidence_word: string | null
  source: string | null
  scope: string | null
  ref: Ref[]
}

export interface Coverage {
  matched: number
  unconfirmed: number
  total: number
  basis: 'query' | 'persona'
}

export interface Explanation {
  matches: ExplanationLine[]
  tradeoffs: ExplanationLine[]
  not_matching: ExplanationLine[]
  coverage: Coverage
  columns: Column[]
}

export interface HotelRank {
  hotel_id: string
  name: string
  accommodation_type: string
  score: number
  confirmed: boolean
  not_confirmed_keys: string[]
  price_from: number | null
  price_to: number | null
  price_known: boolean
  price_is_demo: true
  over_budget: boolean
  budget: number | null
  explanation: Explanation
}

export interface ApiRelaxation {
  key: string
  found_now: number
  found_if_relaxed: number
  action: 'make_preferred' | 'remove'
}

export type PersonaId = 'business' | 'family' | 'solo'

export interface SearchResponse {
  parser: 'llm' | 'rules'
  persona: PersonaId
  persona_source: 'request' | 'query' | 'default'
  criteria: ApiCriterion[]
  confirmed: HotelRank[]
  not_confirmed: HotelRank[]
  found: number
  excluded: number
  total: number
  relaxations: ApiRelaxation[]
}

export interface SearchRequest {
  text?: string
  criteria?: ApiCriterion[]
  persona?: PersonaId | null
  limit?: number
  offset?: number
}

export interface HotelQuestion {
  key: string
  reason: string
  question: string
  asked_at: string
  answer_text: string | null
  answered_at: string | null
  simulated: boolean
}

export interface HotelReport {
  hotel_id: string
  summary: string
  characteristics: Array<{
    key: string
    title: string
    steps: string[]
    sources: Array<{ id: string; name: string; url: string }>
    retrieved_at: string | null
    valid_until: string | null
  }>
  hotelier: { steps: string[]; questions: ReportQuestion[] }
}

/** Поля — по backend/search/trace.py: `reason` уже словами по-русски. */
export interface ReportQuestion {
  key: string
  reason: string
  question: string
  answer_text: string | null
  simulated: boolean
}
