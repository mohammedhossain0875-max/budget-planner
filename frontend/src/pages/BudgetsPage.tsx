import { useState, type FormEvent } from 'react'
import { useBudgets, useCategories, useSetBudget, useStopBudget } from '../api/hooks'
import type { BudgetStatus, MonthBudgets } from '../api/types'
import { Button, Card, EmptyState, ErrorBox, Field, inputClass, Loading, PageHeader } from '../components/ui'
import { categoryLabel, currentMonth, formatMoney, fromCents, monthLabel, toCents } from '../lib/format'

const STATUS = {
  ok: { bar: 'bg-brand-600', text: 'text-slate-500' },
  near: { bar: 'bg-amber-500', text: 'text-amber-700' },
  over: { bar: 'bg-red-600', text: 'text-red-600' },
}

/** What the form starts with. `id` changes on every click, so the form resets each time. */
interface Draft {
  id: number
  category: string
  amount: string
}

export function BudgetsPage() {
  const [month, setMonth] = useState(currentMonth())
  const [draft, setDraft] = useState<Draft>({ id: 0, category: 'groceries', amount: '' })
  const budgets = useBudgets(month)
  const stopBudget = useStopBudget()

  function edit(category: string, amount = '') {
    setDraft((previous) => ({ id: previous.id + 1, category, amount }))
  }

  function handleStop(category: string) {
    const ok = window.confirm(
      `Stop the ${category} budget from ${monthLabel(month)} on? Earlier months keep it. Any changes planned for later are removed.`,
    )
    if (ok) stopBudget.mutate({ category, from_month: month })
  }

  const data = budgets.data

  return (
    <>
      <PageHeader
        title="Budgets"
        subtitle="Monthly limits per category. Each one repeats until you change it."
        actions={
          <label className="flex items-center gap-2 text-sm text-slate-600">
            Month
            <input type="month" className={`${inputClass} w-auto`} value={month}
              onChange={(e) => e.target.value && setMonth(e.target.value)} />
          </label>
        }
      />
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="flex min-w-0 flex-col gap-4 lg:col-span-2">
          <ErrorBox error={budgets.error ?? stopBudget.error} />
          {budgets.isPending && <Loading />}
          {data && data.budgets.length === 0 && (
            <EmptyState title={`No budgets for ${monthLabel(month)}`}>
              Set your first one with the form, e.g. groceries: 400 {data.currency} a month.
            </EmptyState>
          )}
          {data && data.budgets.length > 0 && (
            <>
              <TotalCard data={data} />
              {data.budgets.map((budget) => (
                <BudgetCard key={budget.category} budget={budget} currency={data.currency}
                  onChange={() => edit(budget.category, budget.amount)} onStop={() => handleStop(budget.category)} />
              ))}
            </>
          )}
          {data && data.unbudgeted.length > 0 && (
            <Card>
              <h2 className="font-semibold text-slate-900">Spending without a budget</h2>
              <ul className="mt-2 divide-y divide-slate-100">
                {data.unbudgeted.map((row) => (
                  <li key={row.category} className="flex items-center justify-between gap-4 py-1.5 text-sm">
                    <span>{categoryLabel(row.category)}</span>
                    <span className="flex items-center gap-2">
                      {formatMoney(row.spent, data.currency)}
                      <button type="button" onClick={() => edit(row.category)}
                        aria-label={`Set a budget for ${row.category}`}
                        className="rounded-lg px-2 py-1 font-medium text-brand-600 hover:bg-brand-50">
                        Set budget
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
        <BudgetForm key={`${draft.id}-${month}`} draft={draft} month={month} currency={data?.currency} />
      </div>
    </>
  )
}

function TotalCard({ data }: { data: MonthBudgets }) {
  const left = toCents(data.total_budget) - toCents(data.total_spent)
  return (
    <Card className="flex flex-wrap gap-x-8 gap-y-2 bg-brand-50">
      <div>
        <p className="text-sm text-slate-600">Total budget</p>
        <p className="text-xl font-semibold">{formatMoney(data.total_budget, data.currency)}</p>
      </div>
      <div>
        <p className="text-sm text-slate-600">Spent</p>
        <p className="text-xl font-semibold">{formatMoney(data.total_spent, data.currency)}</p>
      </div>
      <div>
        <p className="text-sm text-slate-600">{left < 0 ? 'Over budget by' : 'Left'}</p>
        <p className={`text-xl font-semibold ${left < 0 ? 'text-red-600' : ''}`}>
          {formatMoney(fromCents(Math.abs(left)), data.currency)}
        </p>
      </div>
    </Card>
  )
}

function BudgetCard({ budget, currency, onChange, onStop }: {
  budget: BudgetStatus
  currency: string
  onChange: () => void
  onStop: () => void
}) {
  const style = STATUS[budget.status]
  const over = budget.status === 'over'
  const left = formatMoney(budget.remaining.replace('-', ''), currency)
  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-medium text-slate-900">{categoryLabel(budget.category)}</h2>
          <p className="text-sm text-slate-500">Since {monthLabel(budget.start_month)}</p>
        </div>
        <div className="flex gap-1">
          <Button variant="secondary" className="px-3 py-1" onClick={onChange}
            aria-label={`Change the ${budget.category} budget`}>Change</Button>
          <Button variant="danger" className="px-2 py-1" onClick={onStop}
            aria-label={`Stop the ${budget.category} budget`}>Stop</Button>
        </div>
      </div>
      <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-slate-100" role="progressbar"
        aria-label={`${budget.category} budget used`} aria-valuemin={0} aria-valuemax={100}
        aria-valuenow={Math.min(budget.percent_used, 100)} aria-valuetext={`${budget.percent_used}%`}>
        <div className={`h-full rounded-full ${style.bar}`} style={{ width: `${Math.min(budget.percent_used, 100)}%` }} />
      </div>
      <div className="mt-2 flex flex-wrap justify-between gap-x-4 text-sm">
        <p>{formatMoney(budget.spent, currency)} of {formatMoney(budget.amount, currency)} ({budget.percent_used}%)</p>
        <p className={`font-medium ${style.text}`}>
          {over ? `Over by ${left}` : budget.status === 'near' ? `Close to the limit: ${left} left` : `${left} left`}
        </p>
      </div>
    </Card>
  )
}

function BudgetForm({ draft, month, currency }: { draft: Draft; month: string; currency?: string }) {
  const categories = useCategories()
  const setBudget = useSetBudget()
  const [category, setCategory] = useState(draft.category)
  const [amount, setAmount] = useState(draft.amount)
  const [start, setStart] = useState(month)

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setBudget.mutate({ category, amount, start_month: start }, { onSuccess: () => setAmount('') })
  }

  // Budgets limit spending, and salary is only ever income.
  const options = (categories.data ?? [category]).filter((c) => c !== 'salary')

  return (
    <Card className="h-fit">
      <h2 className="mb-4 font-semibold text-slate-900">Set a budget</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <Field label="Category" htmlFor="budget-category">
          <select id="budget-category" className={inputClass} value={category} onChange={(e) => setCategory(e.target.value)}>
            {options.map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
          </select>
        </Field>
        <Field label={`Amount per month${currency ? ` (${currency})` : ''}`} htmlFor="budget-amount">
          <input id="budget-amount" type="number" required min="0.01" step="0.01" inputMode="decimal" placeholder="0.00"
            autoFocus={draft.id > 0} className={inputClass} value={amount} onChange={(e) => setAmount(e.target.value)} />
        </Field>
        <Field label="Starting from" htmlFor="budget-start">
          <input id="budget-start" type="month" required className={inputClass} value={start}
            onChange={(e) => setStart(e.target.value)} />
        </Field>
        <p className="-mt-2 text-xs text-slate-500">Earlier months keep the budget they had.</p>
        <ErrorBox error={setBudget.error} />
        <Button type="submit" disabled={setBudget.isPending}>{setBudget.isPending ? 'Saving…' : 'Save budget'}</Button>
        {setBudget.isSuccess && (
          <p role="status" className="text-sm text-brand-600">
            Saved: {categoryLabel(setBudget.variables.category)} from {monthLabel(setBudget.variables.start_month)}.
          </p>
        )}
      </form>
    </Card>
  )
}
