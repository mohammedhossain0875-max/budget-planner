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

export type Kind = 'expense' | 'income'

export interface Transaction {
  id: number
  account_id: number
  kind: Kind
  amount: Money
  currency: string
  category: string
  occurred_on: string // "2026-11-19"
  note: string | null
  amount_local: Money
  amount_home: Money
  local_currency: string
  home_currency: string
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
