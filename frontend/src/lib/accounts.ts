import type { Account } from '../api/types'
import { fromCents, toCents } from './format'

/** Adds up converted balances in cents. Returns null if any account has no exchange rate. */
export function totalBalance(accounts: Account[], which: 'balance_local' | 'balance_home'): string | null {
  let cents = 0
  for (const account of accounts) {
    const value = account[which]
    if (value === null) return null
    cents += toCents(value)
  }
  return fromCents(cents)
}
