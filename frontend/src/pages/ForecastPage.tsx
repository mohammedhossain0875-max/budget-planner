import { useState, type FormEvent } from 'react'
import { Line } from 'react-chartjs-2'
import { Link } from 'react-router'
import { useAccounts, useCategories, useCreateRecurring, useForecast, useRecurring, useStopRecurring } from '../api/hooks'
import type { Account, Forecast, Frequency, Kind, Recurring } from '../api/types'
import { Button, Card, EmptyState, ErrorBox, Field, inputClass, Loading, PageHeader } from '../components/ui'
import { RATE_COLOR, SHORTFALL_COLOR } from '../lib/charts'
import { forecastHeadline } from '../lib/forecast'
import { categoryLabel, formatDate, formatMoney, monthLabel, todayISO } from '../lib/format'

const EVERY: Record<Frequency, string> = { weekly: 'Every week', monthly: 'Every month', yearly: 'Every year' }

export function ForecastPage() {
  const accounts = useAccounts()
  const list = accounts.data ?? []

  return (
    <>
      <PageHeader title="Forecast" subtitle="How long your money lasts, based on your budgets and recurring items." />
      <ErrorBox error={accounts.error} />
      {accounts.isPending && <Loading />}
      {accounts.isSuccess && list.length === 0 && (
        <EmptyState title="Add an account first">
          The forecast starts from your current balance.{' '}
          <Link to="/accounts" className="text-brand-600 underline">Go to Accounts</Link>
        </EmptyState>
      )}
      {list.length > 0 && (
        <>
          <ForecastSection />
          <div className="mt-6 grid gap-6 lg:grid-cols-3">
            <div className="min-w-0 lg:col-span-2"><RecurringList /></div>
            <NewRecurringForm accounts={list} />
          </div>
        </>
      )}
    </>
  )
}

function ForecastSection() {
  const forecast = useForecast()
  if (forecast.isPending) return <Loading />
  if (!forecast.data) return <ErrorBox error={forecast.error} />
  const data = forecast.data
  if (!data.has_plan) {
    return (
      <EmptyState title="Tell the app what you expect to spend">
        <Link to="/budgets" className="text-brand-600 underline">Set your budgets</Link>, and add regular payments like
        rent with the form below. Then you'll see how long your money lasts.
      </EmptyState>
    )
  }
  const { title, detail, short } = forecastHeadline(data)
  return (
    <Card className="min-w-0">
      <p className={`text-2xl font-semibold ${short ? 'text-amber-700' : 'text-brand-600'}`}>{title}</p>
      <p className="mt-1 text-sm text-slate-500">
        {detail} You have {formatMoney(data.balance, data.currency)} today.
      </p>
      <BalanceChart data={data} />
      <MonthTable data={data} />
      {data.not_counted.length > 0 && (
        <p className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
          <strong className="font-medium">Not counted:</strong>{' '}
          {data.not_counted.map((row) => `${categoryLabel(row.category)} (${formatMoney(row.spent, data.currency)})`).join(', ')}.
          You spent this in the last 90 days, but there's no budget for it, so your money may run out sooner.{' '}
          <Link to="/budgets" className="underline">Add budgets</Link>
        </p>
      )}
      <p className="mt-3 text-xs text-slate-500">
        An estimate. It assumes you spend your full budgets and uses today's exchange rate.
      </p>
    </Card>
  )
}

function BalanceChart({ data }: { data: Forecast }) {
  const balances = [data.balance, ...data.months.map((m) => m.end_balance)].map(Number)
  const color = (balance: number) => (balance < 0 ? SHORTFALL_COLOR : RATE_COLOR)
  return (
    <div className="relative mt-5 h-56" role="img"
      aria-label={`Expected balance at the end of each month, from ${formatMoney(data.balance, data.currency)} today to ${formatMoney(data.months.at(-1)!.end_balance, data.currency)} at the end of ${monthLabel(data.months.at(-1)!.month)}`}>
      <Line
        data={{
          labels: ['Today', ...data.months.map((m) => `End of ${monthLabel(m.month)}`)],
          datasets: [{
            data: balances,
            borderColor: RATE_COLOR,
            pointBackgroundColor: balances.map(color),
            pointBorderColor: balances.map(color),
            segment: { borderColor: (ctx) => color(ctx.p1.parsed.y ?? 0) },
            borderWidth: 2,
            pointRadius: 3,
          }],
        }}
        options={{
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          scales: {
            y: { grid: { color: (ctx) => (ctx.tick.value === 0 ? '#94a3b8' : '#f1f5f9') }, ticks: { maxTicksLimit: 6 } },
            x: { grid: { display: false }, ticks: { maxTicksLimit: 6, maxRotation: 0, autoSkipPadding: 16 } },
          },
          plugins: {
            legend: { display: false },
            tooltip: { callbacks: { label: (ctx) => ` ${formatMoney(String(ctx.parsed.y), data.currency)}` } },
          },
        }}
      />
    </div>
  )
}

function MonthTable({ data }: { data: Forecast }) {
  return (
    <details className="mt-4 text-sm">
      <summary className="cursor-pointer font-medium text-brand-600">How it's calculated, month by month</summary>
      <div className="relative mt-3 overflow-x-auto">
        <table className="w-full min-w-[640px]">
          <thead className="border-b border-slate-200 text-left text-slate-500">
            <tr>
              <th className="py-2 font-medium">Month</th>
              <th className="py-2 text-right font-medium">Recurring income</th>
              <th className="py-2 text-right font-medium">Recurring expenses</th>
              <th className="py-2 text-right font-medium">Rest of budgets</th>
              <th className="py-2 text-right font-medium">Lowest balance</th>
              <th className="py-2 text-right font-medium">Balance at the end</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data.months.map((m, i) => (
              <tr key={m.month}>
                <td className="py-2">{monthLabel(m.month)}{i === 0 && <span className="text-slate-500"> (what's left)</span>}</td>
                <td className="py-2 text-right">{formatMoney(m.income, data.currency)}</td>
                <td className="py-2 text-right">{formatMoney(m.recurring, data.currency)}</td>
                <td className="py-2 text-right">{formatMoney(m.everyday, data.currency)}</td>
                <td className={`py-2 text-right ${m.lowest_balance.startsWith('-') ? 'text-red-600' : ''}`}>
                  {formatMoney(m.lowest_balance, data.currency)}
                </td>
                <td className={`py-2 text-right font-medium ${m.end_balance.startsWith('-') ? 'text-red-600' : ''}`}>
                  {formatMoney(m.end_balance, data.currency)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}

function RecurringList() {
  const recurring = useRecurring()
  const stop = useStopRecurring()

  function handleStop(item: Recurring) {
    if (window.confirm(`Stop "${item.name}"? Payments already added stay in your transactions.`)) stop.mutate(item.id)
  }

  const items = recurring.data ?? []
  return (
    <div className="flex flex-col gap-4">
      <ErrorBox error={recurring.error ?? stop.error} />
      {recurring.isPending && <Loading />}
      {recurring.isSuccess && items.length === 0 && (
        <EmptyState title="No recurring items yet">
          Add things like rent, your phone plan, or money your family sends every month.
        </EmptyState>
      )}
      {items.map((item) => (
        <Card key={item.id} className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-medium text-slate-900">{item.name}</h2>
            <p className="text-sm text-slate-500">
              {EVERY[item.frequency]} · {categoryLabel(item.category)} · {item.account_name}
            </p>
            <p className="text-sm text-slate-500">Next: {formatDate(item.next_due)}</p>
          </div>
          <div className="flex items-center gap-3">
            <p className={`font-semibold ${item.kind === 'income' ? 'text-brand-600' : 'text-slate-900'}`}>
              {item.kind === 'income' ? '+' : '−'} {formatMoney(item.amount, item.currency)}
            </p>
            <Button variant="danger" className="px-2 py-1" onClick={() => handleStop(item)} aria-label={`Stop ${item.name}`}>
              Stop
            </Button>
          </div>
        </Card>
      ))}
    </div>
  )
}

function NewRecurringForm({ accounts }: { accounts: Account[] }) {
  const categories = useCategories()
  const create = useCreateRecurring()
  const [kind, setKind] = useState<Kind>('expense')
  const [name, setName] = useState('')
  const [accountId, setAccountId] = useState(accounts[0].id)
  const [amount, setAmount] = useState('')
  const [category, setCategory] = useState('rent')
  const [frequency, setFrequency] = useState<Frequency>('monthly')
  const [start, setStart] = useState('')

  const account = accounts.find((a) => a.id === accountId) ?? accounts[0]

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    create.mutate(
      { account_id: account.id, name, kind, amount, category, frequency, start_on: start },
      {
        onSuccess: () => {
          setName('')
          setAmount('')
          setStart('')
        },
      },
    )
  }

  return (
    <Card className="h-fit">
      <h2 className="mb-4 font-semibold text-slate-900">Add a recurring item</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="grid grid-cols-2 gap-1 rounded-lg bg-slate-100 p-1" role="radiogroup" aria-label="Type">
          {(['expense', 'income'] as const).map((k) => (
            <button key={k} type="button" role="radio" aria-checked={kind === k} onClick={() => {
              setKind(k)
              setCategory(k === 'income' ? 'family support' : 'rent')
            }}
              className={`rounded-md py-1.5 text-sm font-medium capitalize ${kind === k ? 'bg-white shadow-sm' : 'text-slate-500'}`}>
              {k}
            </button>
          ))}
        </div>
        <Field label="Name" htmlFor="rec-name">
          <input id="rec-name" required maxLength={100} className={inputClass} value={name}
            placeholder={kind === 'income' ? 'e.g. Money from home' : 'e.g. Rent, phone plan'}
            onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Account" htmlFor="rec-account">
          <select id="rec-account" className={inputClass} value={account.id}
            onChange={(e) => setAccountId(Number(e.target.value))}>
            {accounts.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.currency})</option>)}
          </select>
        </Field>
        <Field label={`Amount (${account.currency})`} htmlFor="rec-amount">
          <input id="rec-amount" type="number" required min="0.01" step="0.01" inputMode="decimal" placeholder="0.00"
            className={inputClass} value={amount} onChange={(e) => setAmount(e.target.value)} />
        </Field>
        <Field label="Category" htmlFor="rec-category">
          <select id="rec-category" className={inputClass} value={category} onChange={(e) => setCategory(e.target.value)}>
            {(categories.data ?? [category]).map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
          </select>
        </Field>
        <Field label="Repeats" htmlFor="rec-frequency">
          <select id="rec-frequency" className={inputClass} value={frequency}
            onChange={(e) => setFrequency(e.target.value as Frequency)}>
            {Object.entries(EVERY).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </Field>
        <Field label="Next due" htmlFor="rec-start">
          <input id="rec-start" type="date" required min={todayISO()} className={inputClass} value={start}
            onChange={(e) => setStart(e.target.value)} />
        </Field>
        <p className="-mt-2 text-xs text-slate-500">It's added to your transactions automatically on each due date.</p>
        <ErrorBox error={create.error} />
        <Button type="submit" disabled={create.isPending}>{create.isPending ? 'Saving…' : 'Add recurring item'}</Button>
      </form>
    </Card>
  )
}
