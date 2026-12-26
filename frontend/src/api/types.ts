// These mirror the Pydantic schemas in backend/app/schemas.py.
// Money comes back as strings like "37.50" so no precision is lost on the way.

export type Money = string

export interface User {
  id: number
  email: string
  home_currency: string
  local_currency: string
}

export interface Account {
  id: number
  name: string
  currency: string
  opening_balance: Money
  balance: Money
  balance_local: Money | null // null if no exchange rate was available
  balance_home: Money | null
  local_currency: string
  home_currency: string
}

// What you can create from the transaction form
export type Kind = 'expense' | 'income'
// What can appear in an account's history (transfers create the last two)
export type TransactionKind = Kind | 'transfer_out' | 'transfer_in'

export interface Transaction {
  id: number
  account_id: number
  kind: TransactionKind
  amount: Money
  currency: string
  category: string
  occurred_on: string // "2026-11-19"
  note: string | null
  amount_local: Money
  amount_home: Money
  local_currency: string
  home_currency: string
  transfer_id: number | null // set if this row is part of a transfer (or its fee)
  transfer_account_id: number | null // the other account in that transfer
  recurring_id: number | null // set if a recurring item added this row
}

export interface Transfer {
  id: number
  from_account_id: number
  from_account_name: string
  to_account_id: number
  to_account_name: string
  amount_sent: Money
  currency_sent: string
  amount_received: Money
  currency_received: string
  fee: Money // in currency_sent
  occurred_on: string
  note: string | null
  market_rate: string // 1 currency_sent = market_rate currency_received
  effective_rate: string // the rate you actually got
  market_amount: Money // what the market rate would have given
  rate_cost: Money // how much less you received than at the market rate
  rate_cost_percent: string
}

export interface NewTransfer {
  from_account_id: number
  to_account_id: number
  amount_sent: Money
  amount_received?: Money // leave out to use the market rate
  fee?: Money
  occurred_on?: string
  note?: string
}

export interface Conversion {
  from_currency: string
  to_currency: string
  on: string
  rate: string
  amount: Money
  converted: Money
}

export interface CategoryTotal {
  category: string
  total_local: Money
  total_home: Money
}

export interface MonthSummary {
  month: string
  local_currency: string
  home_currency: string
  income_local: Money
  income_home: Money
  expenses_local: Money
  expenses_home: Money
  net_local: Money
  net_home: Money
  expenses_by_category: CategoryTotal[]
}

export interface BudgetStatus {
  category: string
  amount: Money
  start_month: string // "2026-11": when this amount took effect
  spent: Money
  remaining: Money // negative when over budget
  percent_used: number
  status: 'ok' | 'near' | 'over'
}

export interface MonthBudgets {
  month: string
  currency: string
  total_budget: Money
  total_spent: Money // only in categories that have a budget
  budgets: BudgetStatus[]
  unbudgeted: { category: string; spent: Money }[]
}

export interface NewBudget {
  category: string
  amount: Money
  start_month: string
}

export type Frequency = 'weekly' | 'monthly' | 'yearly'

export interface NewRecurring {
  account_id: number
  name: string
  kind: Kind
  amount: Money
  category: string
  frequency: Frequency
  start_on: string // the next time it's due
}

export interface Recurring {
  id: number
  name: string
  account_id: number
  account_name: string
  kind: Kind
  amount: Money
  currency: string
  category: string
  frequency: Frequency
  next_due: string
}

export interface ForecastMonth {
  month: string
  income: Money
  recurring: Money
  everyday: Money // what's left of the budgets after recurring expenses
  lowest_balance: Money // can be negative even if the month ends above zero
  end_balance: Money
}

export interface Forecast {
  currency: string
  today: string
  balance: Money
  runs_out_on: string | null // null = not within months_checked
  months_checked: number
  has_plan: boolean
  months: ForecastMonth[]
  not_counted: { category: string; spent: Money }[]
}

export interface RatePoint {
  on: string
  rate: string
}

export interface RateHistory {
  from_currency: string
  to_currency: string
  latest: RatePoint
  lowest: RatePoint
  highest: RatePoint
  average: string
  points: RatePoint[] // one per weekday, oldest first
}

export interface NewComparison {
  from_currency: string
  to_currency: string
  amount: Money
  quotes: { name: string; fee: Money; rate: string }[]
}

export interface Comparison {
  from_currency: string
  to_currency: string
  amount: Money
  market_rate: string
  market_amount: Money
  results: {
    name: string
    fee: Money
    rate: string
    received: Money
    total_cost: Money // fee and rate together. Negative = better than market
    total_cost_percent: string
    less_than_best: Money
  }[] // best first
}

export interface NewAlert {
  from_currency: string
  to_currency: string
  target_rate: string
}

export interface RateAlert extends NewAlert {
  id: number
  direction: 'above' | 'below'
  active: boolean
  triggered_at: string | null // when the email was sent, UTC
  triggered_rate: string | null
}

export interface NewAccount {
  name: string
  currency: string
  opening_balance: Money
}

export interface NewTransaction {
  account_id: number
  kind: Kind
  amount: Money
  category: string
  occurred_on?: string
  note?: string
}

export interface TransactionFilters {
  month?: string
  account_id?: number
  category?: string
}
