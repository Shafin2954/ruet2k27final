export type Status = 'PENDING' | 'APPROVED' | 'SUSPENDED'

export interface Member {
  user_id: string
  email: string
  role: 'BANK' | 'ADMIN'
  bank: string | null
  bank_name: string | null
  status: Status
  created_at: string
}

export interface CaseSummary {
  id: number
  run_id: string
  city_case_id: string
  kind: 'THEFT' | 'RELEASE' | 'DETAILS' | 'DUPLICATE'
  status: 'OPEN' | 'CLOSED'
  outcome: string | null
  headline: string
  stolen_amount: number | null
  frozen_amount: number
  urgent: boolean
  doubt: string | null
  banks: string[]
  llm_cost_usd: number
  opened_at: string
  closed_at: string | null
}

export interface Step {
  id: number
  kind: string
  title: string
  reason: string | null
  doubt: string | null
  ok: boolean
  bank: string | null
  documents: string[]
  evidence: string[]
  city_time: string | null
  at: string
}

export interface Freeze {
  freeze_id: string
  case_id: number
  city_case_id: string
  account_id: string
  bank: string
  amount: number
  kind: 'TEMPORARY' | 'PERMANENT'
  status: string
  basis: string | null
  updated_at: string
}

export interface Hop {
  ref: string
  at: string
  sender: string
  to: string | null
  to_bank: string
  amount: number
}

export interface Holding {
  account_id: string
  bank: string
  received: number
  cashed_out: number
  passed_on: number
  still_there: number | null
  frozen: number
}

export interface MoneyMapData {
  hops?: Hop[]
  holdings?: Holding[]
  victims?: string[]
  roles?: Record<string, string>
}

export interface LinkedCase {
  id: number
  city_case_id: string
  headline: string
  outcome: string | null
  why: string
}

export interface CaseDetail extends CaseSummary {
  message_to_caller: string | null
  report_to_bank: string | null
  money_map: MoneyMapData
  messages: { id: string; bank: string; text: string; is_owner: boolean; sent_at: string }[]
  steps: Step[]
  freezes: Freeze[]
  linked: LinkedCase[]
  corrections: { id: number; was_right: boolean; lesson: string; by: string; bank: string }[]
}

export interface DocumentSummary {
  id: string
  issuer: string
  issuer_name: string
  title: string
  effective: string
  replaces: string | null
  state: 'IN_FORCE' | 'NOT_YET' | 'REPLACED' | 'NOT_VALID'
}

export interface DocumentText {
  id: string
  issuer: string
  title: string
  issued: string
  effective: string
  replaces: string | null
  body: string
}

export interface Notice {
  id: number
  bank: string
  title: string
  body: string
  written_by: string
  created_at: string
}

export interface Overview {
  messages: number
  answered_without_case: number
  outcomes: Record<string, number>
  stolen_total: number
  frozen_total: number
  failures: number
  runs: { id: number; run_id: string; status: string; banks: string[]; started_at: string }[]
}

export interface Activity extends Step {
  run_id: string
  case_id: number | null
  message_id: string | null
}

export interface CostRow {
  name: string
  cost_usd: number
  calls: number
  tokens: number
  average_seconds: number
}

export interface Costs {
  total_usd: number
  cases: number
  failed_calls: number
  by_purpose: CostRow[]
  by_model: CostRow[]
}
