export type Attribution = 'likely_ai' | 'likely_human' | 'uncertain'

export interface SignalScores {
  llm: number | null
  stylometric: number
  lexical: number
}

export interface SubmitResponse {
  content_id: string
  attribution: Attribution
  confidence: number
  signal_scores: SignalScores
  signal_details: {
    llm_reasoning: string
    stylometric_metrics: Record<string, number>
    lexical_matches: {
      matched_markers: Record<string, number>
      hits_per_100_words: number
    }
  }
  label: string
  status: string
  warning?: string
}

export interface AppealResponse {
  appeal_id: string
  content_id: string
  status: string
  message: string
}

export interface LogEntry {
  event: 'classification' | 'appeal'
  content_id: string
  timestamp: string
  creator_id?: string
  attribution?: Attribution
  confidence?: number
  signal_scores?: SignalScores
  status?: string
  appeal_reasoning?: string
  original_attribution?: Attribution
  original_confidence?: number
  word_count?: number
  [key: string]: unknown
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new ApiError(res.status, body.message ?? `Request failed (${res.status})`)
  }
  return body as T
}

export function submitText(text: string, creatorId: string) {
  return request<SubmitResponse>('/submit', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, creator_id: creatorId }),
  })
}

export function submitAppeal(contentId: string, reasoning: string) {
  return request<AppealResponse>('/appeal', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content_id: contentId, creator_reasoning: reasoning }),
  })
}

export function fetchLog(limit = 20) {
  return request<{ entries: LogEntry[] }>(`/log?limit=${limit}`)
}
