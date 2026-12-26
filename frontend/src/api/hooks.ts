// Decision 20: TanStack Query loads data, caches it, tracks loading/error states,
// and refreshes the right data after a change (e.g. new expense -> new balances).

import { keepPreviousData, useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, query } from './client'
import type {
  Account,
  Comparison,
  Conversion,
  Forecast,
  MonthBudgets,
  MonthSummary,
  NewAccount,
  NewAlert,
  NewBudget,
  NewComparison,
  NewRecurring,
  NewTransaction,
  NewTransfer,
  RateAlert,
  RateHistory,
  Recurring,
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
  recurring: ['recurring'] as const,
  forecast: ['forecast'] as const,
  alerts: ['alerts'] as const,
  budgets: (month: string) => ['budgets', month] as const,
  rateHistory: (from: string, to: string, days: number) => ['rate-history', from, to, days] as const,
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
      client.invalidateQueries({ queryKey: ['budgets'] }), // spending changed
      client.invalidateQueries({ queryKey: ['recurring'] }),
      client.invalidateQueries({ queryKey: ['forecast'] }),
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

export function useBudgets(month: string) {
  return useQuery({
    queryKey: keys.budgets(month),
    queryFn: () => api<MonthBudgets>(`/budgets${query({ month })}`),
  })
}

/** A budget also applies to later months, so refresh every month and the forecast. */
function useRefreshBudgets() {
  const client = useQueryClient()
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ['budgets'] }),
      client.invalidateQueries({ queryKey: ['forecast'] }),
    ])
}

export function useSetBudget() {
  const refresh = useRefreshBudgets()
  return useMutation({
    mutationFn: ({ category, ...body }: NewBudget) =>
      api<MonthBudgets>(`/budgets/${encodeURIComponent(category)}`, { method: 'PUT', body: JSON.stringify(body) }),
    onSuccess: refresh,
  })
}

export function useStopBudget() {
  const refresh = useRefreshBudgets()
  return useMutation({
    mutationFn: ({ category, from_month }: { category: string; from_month: string }) =>
      api<void>(`/budgets/${encodeURIComponent(category)}${query({ from_month })}`, { method: 'DELETE' }),
    onSuccess: refresh,
  })
}

export function useRecurring() {
  return useQuery({ queryKey: keys.recurring, queryFn: () => api<Recurring[]>('/recurring') })
}

export function useCreateRecurring() {
  const refresh = useRefreshMoneyData()
  return useMutation({
    mutationFn: (item: NewRecurring) => api<Recurring>('/recurring', { method: 'POST', body: JSON.stringify(item) }),
    onSuccess: refresh, // if it's due today, it's already in the transactions
  })
}

export function useStopRecurring() {
  const refresh = useRefreshMoneyData()
  return useMutation({
    mutationFn: (id: number) => api<void>(`/recurring/${id}`, { method: 'DELETE' }),
    onSuccess: refresh,
  })
}

export function useForecast() {
  return useQuery({ queryKey: keys.forecast, queryFn: () => api<Forecast>('/forecast') })
}

export function useRateHistory(from: string, to: string, days: number) {
  return useQuery({
    queryKey: keys.rateHistory(from, to, days),
    queryFn: () => api<RateHistory>(`/rates/history${query({ from, to, days })}`),
    staleTime: 60 * 60_000, // rates are published once a day
    placeholderData: keepPreviousData, // keep the old line on screen while a new range loads
  })
}

export function useCompare() {
  return useMutation({
    mutationFn: (comparison: NewComparison) =>
      api<Comparison>('/rates/compare', { method: 'POST', body: JSON.stringify(comparison) }),
  })
}

export function useAlerts() {
  return useQuery({ queryKey: keys.alerts, queryFn: () => api<RateAlert[]>('/alerts') })
}

function useAlertChange<T>(change: (input: T) => Promise<unknown>) {
  const client = useQueryClient()
  return useMutation({ mutationFn: change, onSuccess: () => client.invalidateQueries({ queryKey: keys.alerts }) })
}

export function useCreateAlert() {
  return useAlertChange((alert: NewAlert) => api<RateAlert>('/alerts', { method: 'POST', body: JSON.stringify(alert) }))
}

export function useReactivateAlert() {
  return useAlertChange((id: number) => api<RateAlert>(`/alerts/${id}/reactivate`, { method: 'POST' }))
}

export function useDeleteAlert() {
  return useAlertChange((id: number) => api<void>(`/alerts/${id}`, { method: 'DELETE' }))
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
