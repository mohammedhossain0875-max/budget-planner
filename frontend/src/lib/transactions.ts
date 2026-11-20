import type { Account, Transaction } from '../api/types'
import { categoryLabel } from './format'

export function isTransfer(t: Transaction): boolean {
  return t.kind === 'transfer_out' || t.kind === 'transfer_in'
}

/** Money coming into the account (shown with +). */
export function isMoneyIn(t: Transaction): boolean {
  return t.kind === 'income' || t.kind === 'transfer_in'
}

/** "Groceries", or "Transfer to RBC" / "Transfer from Al Rajhi" for transfers. */
export function describe(t: Transaction, accounts: Account[]): string {
  if (!isTransfer(t)) return categoryLabel(t.category)
  const other = accounts.find((a) => a.id === t.transfer_account_id)?.name ?? 'another account'
  return t.kind === 'transfer_out' ? `Transfer to ${other}` : `Transfer from ${other}`
}

/** Tailwind text color for the amount. */
export function amountColor(t: Transaction): string {
  if (isTransfer(t)) return 'text-slate-500' // just moving your own money
  return t.kind === 'income' ? 'text-brand-600' : 'text-slate-900'
}
