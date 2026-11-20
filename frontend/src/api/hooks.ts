// Decision 20: TanStack Query loads data, caches it, tracks loading/error states,
// and refreshes the right data after a change (e.g. new expense -> new balances).

import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, query } from './client'
import type {
  Account,
  Conversion,
  MonthSummary,
  NewAccount,
  NewTransaction,
  NewTransfer,
  Transaction,
  Transfer,
  TransactionFilters,
  User,
} from './types'

// Query keys: TanStack Query caches by these. Related data shares a prefix,
// so one invalidate call can refresh a whole group.
export const keys = {
  me: ['me'] as const,
  accounts: ['accounts'] as const,
  transactions: (filters: TransactionFilters = {}) => ['transactions', filters] as const,
  summary: (month: string) => ['summary', month] as const,
  transfers: ['transfers'] as const,
  conversion: (from: string, to: string, amount: string, on: string) => ['conversion', from, to, amount, on] as const,
  categories: ['categories'] as const,
  currencies: ['currencies'] as const,
}

export function useMe(enabled = true) {
  return useQuery({ queryKey: keys.me, queryFn: () => api<User>('/auth/me'), enabled })
}

export function useCategories() {
  return useQuery({
    queryKey: keys.categories,
    queryFn: () => api<string[]>('/categories'),
    staleTime: Infinity, // never changes while the app runs
  })
}

export function useCurrencies() {
  return useQuery({
    queryKey: keys.currencies,
    queryFn: () => api<string[]>('/currencies'),
    staleTime: Infinity,
  })
}

export function useAccounts() {
  return useQuery({ queryKey: keys.accounts, queryFn: () => api<Account[]>('/accounts') })
}

export function useTransactions(filters: TransactionFilters = {}) {
  return useQuery({
    queryKey: keys.transactions(filters),
    queryFn: () => api<Transaction[]>(`/transactions${query({ ...filters })}`),
  })
}

export function useSummary(month: string) {
  return useQuery({
    queryKey: keys.summary(month),
    queryFn: () => api<MonthSummary>(`/summary${query({ month })}`),
  })
}

/** Summaries for several months at once (for the trend chart). */
export function useSummaries(months: string[]) {
  return useQueries({
    queries: months.map((month) => ({
      queryKey: keys.summary(month),
      queryFn: () => api<MonthSummary>(`/summary${query({ month })}`),
    })),
  })
}

/** After any money change, balances, lists and summaries are all out of date. */
function useRefreshMoneyData() {
  const client = useQueryClient()
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ['accounts'] }),
      client.invalidateQueries({ queryKey: ['transactions'] }),
      client.invalidateQueries({ queryKey: ['summary'] }),
      client.invalidateQueries({ queryKey: ['transfers'] }),
    ])
}

export function useCreateAccount() {
  const refresh = useRefreshMoneyData()
  return useMutation({
    mutationFn: (account: NewAccount) =>
      api<Account>('/accounts', { method: 'POST', body: JSON.stringify(account) }),
    onSuccess: refresh,
  })
}

export function useDeleteAccount() {
  const refresh = useRefreshMoneyData()
  return useMutation({
    mutationFn: (id: number) => api<void>(`/accounts/${id}`, { method: 'DELETE' }),
    onSuccess: refresh,
  })
}

export function useCreateTransaction() {
  const refresh = useRefreshMoneyData()
  return useMutation({
    mutationFn: (transaction: NewTransaction) =>
      api<Transaction>('/transactions', { method: 'POST', body: JSON.stringify(transaction) }),
    onSuccess: refresh,
  })
}

export function useDeleteTransaction() {
  const refresh = useRefreshMoneyData()
  return useMutation({
    mutationFn: (id: number) => api<void>(`/transactions/${id}`, { method: 'DELETE' }),
    onSuccess: refresh,
  })
}

export function useTransfers() {
  return useQuery({ queryKey: keys.transfers, queryFn: () => api<Transfer[]>('/transfers') })
}

export function useCreateTransfer() {
  const refresh = useRefreshMoneyData()
  return useMutation({
    mutationFn: (transfer: NewTransfer) =>
      api<Transfer>('/transfers', { method: 'POST', body: JSON.stringify(transfer) }),
    onSuccess: refresh,
  })
}

export function useDeleteTransfer() {
  const refresh = useRefreshMoneyData()
  return useMutation({
    mutationFn: (id: number) => api<void>(`/transfers/${id}`, { method: 'DELETE' }),
    onSuccess: refresh,
  })
}

/** Market-rate estimate, e.g. 7500 SAR -> CAD on a given day. Only runs once the amount is valid. */
export function useConversion(from: string, to: string, amount: string, on: string) {
  const valid = from !== '' && to !== '' && from !== to && /^\d+(\.\d{1,2})?$/.test(amount) && Number(amount) > 0
  return useQuery({
    queryKey: keys.conversion(from, to, amount, on),
    queryFn: () => api<Conversion>(`/rates/convert${query({ amount, from, to, on })}`),
    enabled: valid,
    staleTime: 5 * 60_000,
  })
}
