import { useState } from 'react'
import { Line } from 'react-chartjs-2'
import { useRateHistory } from '../api/hooks'
import type { RateHistory } from '../api/types'
import { RATE_COLOR } from '../lib/charts'
import { formatDate } from '../lib/format'
import { Card, ErrorBox, Loading } from './ui'

const RANGES = [
  { days: 30, label: '30 days' },
  { days: 90, label: '90 days' },
  { days: 365, label: '1 year' },
]

/** How the rate between two currencies has moved (decisions 31 and 32). */
export function RateHistoryCard({ from, to }: { from: string; to: string }) {
  const [days, setDays] = useState(90)
  const history = useRateHistory(from, to, days)

  return (
    <Card className="mb-6 min-w-0">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-semibold text-slate-900">{from} to {to} market rate</h2>
        <div className="flex gap-1" role="group" aria-label="Period">
          {RANGES.map((range) => (
            <button key={range.days} type="button" aria-pressed={range.days === days} onClick={() => setDays(range.days)}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                range.days === days ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-100'
              }`}>
              {range.label}
            </button>
          ))}
        </div>
      </div>
      <ErrorBox error={history.error} />
      {history.isPending && <Loading />}
      {history.data && (
        <div className={history.isPlaceholderData ? 'opacity-50' : ''}>
          <RateChart history={history.data} />
        </div>
      )}
    </Card>
  )
}

function RateChart({ history }: { history: RateHistory }) {
  const { from_currency: from, to_currency: to, points, latest, lowest, highest } = history
  const show = (rate: string) => Number(rate).toFixed(4)
  const difference = (Number(latest.rate) / Number(history.average) - 1) * 100

  return (
    <>
      <dl className="mb-4 grid grid-cols-2 gap-4 text-sm lg:grid-cols-4">
        <RateStat label="Latest" rate={show(latest.rate)} detail={formatDate(latest.on)} />
        <RateStat label="Average" rate={show(history.average)}
          detail={Math.abs(difference) < 0.05
            ? 'Latest is about the same'
            : `Latest is ${Math.abs(difference).toFixed(1)}% ${difference > 0 ? 'higher' : 'lower'}`} />
        <RateStat label="Highest" rate={show(highest.rate)} detail={formatDate(highest.on)} />
        <RateStat label="Lowest" rate={show(lowest.rate)} detail={formatDate(lowest.on)} />
      </dl>
      <div className="relative h-56" role="img"
        aria-label={`${from} to ${to} rate, ${points.length} days. Latest ${show(latest.rate)}, highest ${show(highest.rate)}, lowest ${show(lowest.rate)}`}>
        <Line
          data={{
            labels: points.map((p) => formatDate(p.on)),
            datasets: [{
              data: points.map((p) => Number(p.rate)),
              borderColor: RATE_COLOR,
              backgroundColor: `${RATE_COLOR}1a`,
              fill: true,
              borderWidth: 2,
              pointRadius: 0,
              pointHitRadius: 12,
            }],
          }}
          options={{
            maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            scales: {
              // Not from zero: daily changes are tiny and would look like a flat line.
              y: { grid: { color: '#f1f5f9' }, ticks: { maxTicksLimit: 5, callback: (value) => Number(value).toFixed(4) } },
              x: { grid: { display: false }, ticks: { maxTicksLimit: 6, maxRotation: 0, autoSkipPadding: 16 } },
            },
            plugins: {
              legend: { display: false },
              tooltip: { callbacks: { label: (ctx) => ` 1 ${from} = ${Number(ctx.parsed.y).toFixed(4)} ${to}` } },
            },
          }}
        />
      </div>
      <p className="mt-3 text-xs text-slate-500">
        A higher rate means more {to} for each {from} you send. Banks usually give you less than the market rate.
      </p>
    </>
  )
}

function RateStat({ label, rate, detail }: { label: string; rate: string; detail: string }) {
  return (
    <div>
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-lg font-semibold text-slate-900">{rate}</dd>
      <dd className="text-xs text-slate-500">{detail}</dd>
    </div>
  )
}
