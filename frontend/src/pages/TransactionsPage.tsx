import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import {
  useAccounts,
  useCategories,
  useCreateTransaction,
  useDeleteTransaction,
  useDeleteTransfer,
  useMe,
  useTransactions,
} from '../api/hooks'
import type { Account, Kind, Transaction, TransactionFilters } from '../api/types'
import { Button, Card, EmptyState, ErrorBox, Field, inputClass, Loading, PageHeader } from '../components/ui'
import { categoryLabel, currentMonth, formatDate, formatMoney, todayISO } from '../lib/format'
import { amountColor, describe, isMoneyIn } from '../lib/transactions'

export function TransactionsPage() {
  const accounts = useAccounts()
  const [filters, setFilters] = useState<TransactionFilters>({ month: currentMonth() })
  const transactions = useTransactions(filters)
  const accountList = accounts.data ?? []

  return (
    <>
      <PageHeader title="Transactions" subtitle="Money in and out. Each one is converted at the exchange rate on its date." />

      {accounts.isSuccess && accountList.length === 0 ? (
        <EmptyState title="Add an account first">
          Transactions belong to an account. <Link to="/accounts" className="text-brand-600 underline">Go to Accounts</Link>
        </EmptyState>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* min-w-0 lets this grid column shrink, so the wide table scrolls inside its card
              instead of stretching the whole page on phones */}
          <div className="flex min-w-0 flex-col gap-4 lg:col-span-2">
            <Filters filters={filters} onChange={setFilters} accounts={accountList} />
            <ErrorBox error={transactions.error} />
            {transactions.isPending ? (
              <Loading />
            ) : (
              <TransactionTable transactions={transactions.data ?? []} accounts={accountList} />
            )}
          </div>
          {accountList.length > 0 && <NewTransactionForm accounts={accountList} />}
        </div>
      )}
    </>
  )
}

function Filters({ filters, onChange, accounts }: {
  filters: TransactionFilters
  onChange: (f: TransactionFilters) => void
  accounts: Account[]
}) {
  const categories = useCategories()
  return (
    <Card className="grid gap-3 sm:grid-cols-3">
      <Field label="Month" htmlFor="filter-month">
        <input id="filter-month" type="month" max={currentMonth()} className={inputClass}
          value={filters.month ?? ''}
          onChange={(e) => onChange({ ...filters, month: e.target.value || undefined })} />
      </Field>
      <Field label="Account" htmlFor="filter-account">
        <select id="filter-account" className={inputClass} value={filters.account_id ?? ''}
          onChange={(e) => onChange({ ...filters, account_id: e.target.value ? Number(e.target.value) : undefined })}>
          <option value="">All accounts</option>
          {accounts.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </select>
      </Field>
      <Field label="Category" htmlFor="filter-category">
        <select id="filter-category" className={inputClass} value={filters.category ?? ''}
          onChange={(e) => onChange({ ...filters, category: e.target.value || undefined })}>
          <option value="">All categories</option>
          {(categories.data ?? []).map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
        </select>
      </Field>
    </Card>
  )
}

function TransactionTable({ transactions, accounts }: { transactions: Transaction[]; accounts: Account[] }) {
  const me = useMe()
  const deleteTransaction = useDeleteTransaction()
  const deleteTransfer = useDeleteTransfer()
  const accountName = (id: number) => accounts.find((a) => a.id === id)?.name ?? '—'

  function handleDelete(t: Transaction) {
    if (t.transfer_id !== null) {
      // Both sides of a transfer (and its fee) belong together.
      if (window.confirm('This is part of a transfer. Delete the whole transfer (both accounts and any fee)?')) {
        deleteTransfer.mutate(t.transfer_id)
      }
    } else if (window.confirm('Delete this transaction?')) {
      deleteTransaction.mutate(t.id)
    }
  }

  if (transactions.length === 0) {
    return <EmptyState title="No transactions match these filters">Try another month, or add one with the form.</EmptyState>
  }

  const home = me.data?.home_currency ?? 'SAR'
  const local = me.data?.local_currency ?? 'CAD'

  return (
    // `relative` keeps the screen-reader-only header (position: absolute) inside the scroll box
    <Card className="relative overflow-x-auto p-0">
      <ErrorBox error={deleteTransaction.error ?? deleteTransfer.error} />
      <table className="w-full min-w-[640px] text-sm">
        <thead className="border-b border-slate-200 bg-slate-50 text-left text-slate-500">
          <tr>
            <th className="px-4 py-3 font-medium">Date</th>
            <th className="px-4 py-3 font-medium">Category</th>
            <th className="px-4 py-3 font-medium">Account</th>
            <th className="px-4 py-3 text-right font-medium">Amount</th>
            <th className="px-4 py-3 text-right font-medium">In {local} / {home}</th>
            <th className="px-4 py-3"><span className="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {transactions.map((t) => {
            const sign = isMoneyIn(t) ? '+' : '−'
            const color = amountColor(t)
            return (
              <tr key={t.id}>
                <td className="whitespace-nowrap px-4 py-3 text-slate-600">{formatDate(t.occurred_on)}</td>
                <td className="px-4 py-3">
                  <p className="font-medium">{describe(t, accounts)}</p>
                  {(t.note || t.recurring_id !== null) && (
                    <p className="text-xs text-slate-500">
                      {[t.note, t.recurring_id !== null && 'Recurring'].filter(Boolean).join(' · ')}
                    </p>
                  )}
                </td>
                <td className="px-4 py-3 text-slate-600">{accountName(t.account_id)}</td>
                <td className={`whitespace-nowrap px-4 py-3 text-right font-medium ${color}`}>
                  {sign} {formatMoney(t.amount, t.currency)}
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-right text-slate-500">
                  {formatMoney(t.amount_local, local)}<br />{formatMoney(t.amount_home, home)}
                </td>
                <td className="px-2 py-3 text-right">
                  <Button variant="danger" className="px-2 py-1"
                    aria-label={`Delete ${describe(t, accounts)} from ${t.occurred_on}`}
                    onClick={() => handleDelete(t)}>
                    Delete
                  </Button>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </Card>
  )
}

function NewTransactionForm({ accounts }: { accounts: Account[] }) {
  const categories = useCategories()
  const createTransaction = useCreateTransaction()
  const [accountId, setAccountId] = useState<number>(accounts[0].id)
  const [kind, setKind] = useState<Kind>('expense')
  const [amount, setAmount] = useState('')
  const [category, setCategory] = useState('groceries')
  const [date, setDate] = useState(todayISO())
  const [note, setNote] = useState('')

  // If the selected account was deleted, fall back to the first one.
  const account = accounts.find((a) => a.id === accountId) ?? accounts[0]

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    createTransaction.mutate(
      { account_id: account.id, kind, amount, category, occurred_on: date, note: note.trim() || undefined },
      {
        onSuccess: () => {
          setAmount('')
          setNote('')
        },
      },
    )
  }

  return (
    <Card className="h-fit">
      <h2 className="mb-4 font-semibold text-slate-900">Add a transaction</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="grid grid-cols-2 gap-1 rounded-lg bg-slate-100 p-1" role="radiogroup" aria-label="Type">
          {(['expense', 'income'] as const).map((k) => (
            <button key={k} type="button" role="radio" aria-checked={kind === k} onClick={() => {
              setKind(k)
              setCategory(k === 'income' ? 'family support' : 'groceries')
            }}
              className={`rounded-md py-1.5 text-sm font-medium capitalize ${kind === k ? 'bg-white shadow-sm' : 'text-slate-500'}`}>
              {k}
            </button>
          ))}
        </div>
        <Field label="Account" htmlFor="t-account">
          <select id="t-account" className={inputClass} value={account.id}
            onChange={(e) => setAccountId(Number(e.target.value))}>
            {accounts.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.currency})</option>)}
          </select>
        </Field>
        <Field label={`Amount (${account.currency})`} htmlFor="t-amount">
          <input id="t-amount" type="number" required min="0.01" step="0.01" inputMode="decimal" placeholder="0.00"
            className={inputClass} value={amount} onChange={(e) => setAmount(e.target.value)} />
        </Field>
        <Field label="Category" htmlFor="t-category">
          <select id="t-category" className={inputClass} value={category} onChange={(e) => setCategory(e.target.value)}>
            {(categories.data ?? [category]).map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
          </select>
        </Field>
        <Field label="Date" htmlFor="t-date">
          {/* Decision 6: no future dates (yet) */}
          <input id="t-date" type="date" required max={todayISO()} className={inputClass}
            value={date} onChange={(e) => setDate(e.target.value)} />
        </Field>
        <Field label="Note (optional)" htmlFor="t-note">
          <input id="t-note" maxLength={255} placeholder="e.g. Costco" className={inputClass}
            value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        <ErrorBox error={createTransaction.error} />
        <Button type="submit" disabled={createTransaction.isPending}>
          {createTransaction.isPending ? 'Saving…' : `Add ${kind}`}
        </Button>
      </form>
    </Card>
  )
}
