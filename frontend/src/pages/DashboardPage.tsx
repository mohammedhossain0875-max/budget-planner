import { useState } from 'react'
import { Bar, Doughnut } from 'react-chartjs-2'
import { Link } from 'react-router'
import { useAccounts, useForecast, useMe, useSummaries, useSummary, useTransactions } from '../api/hooks'
import type { Account, MonthSummary } from '../api/types'
import { Card, EmptyState, ErrorBox, Loading, PageHeader, inputClass } from '../components/ui'
import { totalBalance } from '../lib/accounts'
import { CATEGORY_COLORS, EXPENSE_COLOR, INCOME_COLOR } from '../lib/charts'
import { forecastHeadline } from '../lib/forecast'
import { categoryLabel, currentMonth, formatDate, formatMoney, lastMonths, monthLabel } from '../lib/format'
import { amountColor, describe, isMoneyIn } from '../lib/transactions'

export function DashboardPage() {
  const me = useMe()
  const accounts = useAccounts()
  const [month, setMonth] = useState(currentMonth())
  const summary = useSummary(month)

  const local = me.data?.local_currency ?? 'CAD'
  const home = me.data?.home_currency ?? 'SAR'

  if (accounts.isPending) return <Loading />
  if (accounts.isSuccess && accounts.data.length === 0) {
    return (
      <>
        <PageHeader title="Dashboard" />
        <EmptyState title="Welcome! Let's set up your money.">
          Start by adding your accounts, e.g. your bank at home in {home} and your bank here in {local}.
          <div className="mt-4">
            <Link to="/accounts" className="rounded-lg bg-brand-600 px-4 py-2 font-medium text-white hover:bg-brand-700">
              Add an account
            </Link>
          </div>
        </EmptyState>
      </>
    )
  }

  const list = accounts.data ?? []

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle={monthLabel(month)}
        actions={
          <label className="flex items-center gap-2 text-sm text-slate-600">
            Month
            <input type="month" max={currentMonth()} className={`${inputClass} w-auto`} value={month}
              onChange={(e) => e.target.value && setMonth(e.target.value)} />
          </label>
        }
      />
      <ErrorBox error={accounts.error ?? summary.error} />

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Total balance" primary={formatMoney(totalBalance(list, 'balance_local'), local)}
          secondary={formatMoney(totalBalance(list, 'balance_home'), home)} />
        <Stat label="Spent" primary={formatMoney(summary.data?.expenses_local, local)}
          secondary={formatMoney(summary.data?.expenses_home, home)} />
        <Stat label="Income" primary={formatMoney(summary.data?.income_local, local)}
          secondary={formatMoney(summary.data?.income_home, home)} />
        <Stat label="Net" primary={formatMoney(summary.data?.net_local, local)}
          secondary={formatMoney(summary.data?.net_home, home)}
          tone={summary.data && summary.data.net_local.startsWith('-') ? 'negative' : 'positive'} />
      </div>

      <ForecastCard />

      <div className="mt-6 grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <h2 className="mb-4 font-semibold text-slate-900">Spending by category</h2>
          {summary.isPending ? <Loading /> : <CategoryChart summary={summary.data} />}
        </Card>
        <Card className="lg:col-span-3">
          <h2 className="mb-4 font-semibold text-slate-900">Last 6 months ({local})</h2>
          <TrendChart endMonth={month} currency={local} />
        </Card>
      </div>

      <RecentTransactions month={month} local={local} accounts={list} />
    </>
  )
}

function ForecastCard() {
  const forecast = useForecast()
  if (!forecast.data) return null // an extra: the dashboard works fine without it
  const { title, detail, short } = forecastHeadline(forecast.data)
  return (
    <Card className="mt-4 flex flex-wrap items-center justify-between gap-3">
      {forecast.data.has_plan ? (
        <div>
          <p className={`font-semibold ${short ? 'text-amber-700' : 'text-brand-600'}`}>{title}</p>
          <p className="text-sm text-slate-500">{detail}</p>
        </div>
      ) : (
        <p className="text-sm text-slate-600">Want to know how long your money will last?</p>
      )}
      <Link to="/forecast" className="text-sm font-medium text-brand-600 hover:underline">
        {forecast.data.has_plan ? 'See forecast' : 'Set up your forecast'}
      </Link>
    </Card>
  )
}

function Stat({ label, primary, secondary, tone }: {
  label: string
  primary: string
  secondary: string
  tone?: 'positive' | 'negative'
}) {
  const color = tone === 'negative' ? 'text-red-600' : tone === 'positive' ? 'text-brand-600' : 'text-slate-900'
  return (
    <Card>
      <p className="text-sm text-slate-500">{label}</p>
      <p className={`mt-1 text-2xl font-semibold ${color}`}>{primary}</p>
      <p className="mt-1 text-sm text-slate-500">{secondary}</p>
    </Card>
  )
}

function CategoryChart({ summary }: { summary: MonthSummary | undefined }) {
  const rows = summary?.expenses_by_category ?? []
  if (!summary || rows.length === 0) {
    return <p className="py-10 text-center text-sm text-slate-500">No spending this month yet.</p>
  }
  const data = {
    labels: rows.map((r) => categoryLabel(r.category)),
    datasets: [{
      data: rows.map((r) => Number(r.total_local)),
      backgroundColor: rows.map((r) => CATEGORY_COLORS[r.category] ?? '#94a3b8'),
      borderWidth: 2,
      borderColor: '#ffffff',
    }],
  }
  return (
    <div className="mx-auto max-w-xs" role="img"
      aria-label={`Spending by category: ${rows.map((r) => `${r.category} ${r.total_local} ${summary.local_currency}`).join(', ')}`}>
      <Doughnut
        data={data}
        options={{
          cutout: '62%',
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 12, padding: 12 } },
            tooltip: {
              callbacks: {
                // Show both currencies on hover
                label: (ctx) => {
                  const row = rows[ctx.dataIndex]
                  return ` ${formatMoney(row.total_local, summary.local_currency)} · ${formatMoney(row.total_home, summary.home_currency)}`
                },
              },
            },
          },
        }}
      />
    </div>
  )
}

function TrendChart({ endMonth, currency }: { endMonth: string; currency: string }) {
  const months = lastMonths(6, endMonth)
  const results = useSummaries(months)
  if (results.some((r) => r.isPending)) return <Loading />
  const error = results.find((r) => r.error)?.error
  if (error) return <ErrorBox error={error} />

  const summaries = results.map((r) => r.data!)
  const data = {
    labels: months.map((m) => monthLabel(m, 'short')),
    datasets: [
      { label: 'Income', data: summaries.map((s) => Number(s.income_local)), backgroundColor: INCOME_COLOR, borderRadius: 4 },
      { label: 'Expenses', data: summaries.map((s) => Number(s.expenses_local)), backgroundColor: EXPENSE_COLOR, borderRadius: 4 },
    ],
  }
  return (
    <div className="h-72" role="img" aria-label={`Income and expenses for the last 6 months in ${currency}`}>
      <Bar
        data={data}
        options={{
          maintainAspectRatio: false,
          scales: { y: { beginAtZero: true, grid: { color: '#f1f5f9' } }, x: { grid: { display: false } } },
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 12 } },
            tooltip: { callbacks: { label: (ctx) => ` ${ctx.dataset.label}: ${formatMoney(String(ctx.parsed.y), currency)}` } },
          },
        }}
      />
    </div>
  )
}

function RecentTransactions({ month, local, accounts }: { month: string; local: string; accounts: Account[] }) {
  const transactions = useTransactions({ month })
  const recent = (transactions.data ?? []).slice(0, 5)
  return (
    <Card className="mt-6">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="font-semibold text-slate-900">Recent transactions</h2>
        <Link to="/transactions" className="text-sm font-medium text-brand-600 hover:underline">See all</Link>
      </div>
      {transactions.isPending && <Loading />}
      {transactions.isSuccess && recent.length === 0 && (
        <p className="py-4 text-sm text-slate-500">Nothing this month yet.</p>
      )}
      <ul className="divide-y divide-slate-100">
        {recent.map((t) => (
          <li key={t.id} className="flex items-center justify-between gap-4 py-2.5 text-sm">
            <div>
              <p className="font-medium">{describe(t, accounts)}{t.note && <span className="font-normal text-slate-500"> · {t.note}</span>}</p>
              <p className="text-xs text-slate-500">{formatDate(t.occurred_on)}</p>
            </div>
            <p className={`font-medium ${amountColor(t)}`}>
              {isMoneyIn(t) ? '+' : '−'} {formatMoney(t.amount_local, local)}
            </p>
          </li>
        ))}
      </ul>
    </Card>
  )
}
