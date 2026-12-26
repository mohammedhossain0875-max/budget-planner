import { useRef, useState, type FormEvent } from 'react'
import { useCompare } from '../api/hooks'
import type { Comparison } from '../api/types'
import { formatMoney } from '../lib/format'
import { Button, Card, ErrorBox, inputClass } from './ui'

interface Row {
  id: number
  name: string
  fee: string
  rate: string
}

/** Decision 40: you type what each provider shows you, so the answer is always up to date. */
export function CompareCard({ amount, from, to }: { amount: string; from: string; to: string }) {
  const compare = useCompare()
  const nextId = useRef(2)
  const [rows, setRows] = useState<Row[]>([
    { id: 0, name: 'My bank', fee: '', rate: '' },
    { id: 1, name: '', fee: '', rate: '' },
  ])

  function change(id: number, values: Partial<Row>) {
    setRows(rows.map((row) => (row.id === id ? { ...row, ...values } : row)))
    compare.reset() // the old result no longer matches
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    compare.mutate({
      from_currency: from,
      to_currency: to,
      amount,
      quotes: rows.map(({ name, fee, rate }) => ({ name, fee: fee || '0', rate })),
    })
  }

  // Hide a result that was for a different amount in the converter.
  const result = compare.data && compare.variables.amount === amount ? compare.data : null

  return (
    <Card className="mb-6">
      <h2 className="font-semibold text-slate-900">Compare transfer providers</h2>
      <p className="mt-1 text-sm text-slate-500">
        Look up {amount ? formatMoney(amount, from) : 'your amount'} on each provider's site, then enter the fee and rate it shows you.
      </p>
      <form onSubmit={handleSubmit} className="mt-4 flex flex-col gap-4">
        {/* Phones use the placeholders; the fields themselves have labels for screen readers */}
        <div aria-hidden className="-mb-3 hidden grid-cols-[2fr_1fr_1fr_4.5rem] gap-2 text-sm font-medium text-slate-700 sm:grid">
          <span>Provider</span><span>Fee ({from})</span><span>1 {from} in {to}</span>
        </div>
        {rows.map((row, i) => (
          <fieldset key={row.id} className="grid items-center gap-2 border-b border-slate-100 pb-4 sm:grid-cols-[2fr_1fr_1fr_4.5rem] sm:border-0 sm:pb-0">
            <legend className="sr-only">Provider {i + 1}</legend>
            <input required maxLength={50} aria-label={`Provider ${i + 1} name`} placeholder="Provider, e.g. Wise"
              className={inputClass} value={row.name} onChange={(e) => change(row.id, { name: e.target.value })} />
            <input type="number" min="0" step="0.01" inputMode="decimal" aria-label={`Provider ${i + 1} fee in ${from}`}
              placeholder={`Fee (${from})`} className={inputClass} value={row.fee}
              onChange={(e) => change(row.id, { fee: e.target.value })} />
            <input type="number" required min="0.000001" step="0.000001" inputMode="decimal"
              aria-label={`Provider ${i + 1} rate: ${to} for 1 ${from}`} placeholder={`1 ${from} = ? ${to}`}
              className={inputClass} value={row.rate} onChange={(e) => change(row.id, { rate: e.target.value })} />
            <Button type="button" variant="danger" className="px-2 py-1" disabled={rows.length <= 2}
              aria-label={`Remove provider ${i + 1}`}
              onClick={() => { setRows(rows.filter((r) => r.id !== row.id)); compare.reset() }}>
              Remove
            </Button>
          </fieldset>
        ))}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={compare.isPending || !(Number(amount) > 0)}>
            {compare.isPending ? 'Comparing…' : 'Compare'}
          </Button>
          <Button type="button" variant="secondary" disabled={rows.length >= 10}
            onClick={() => { setRows([...rows, { id: nextId.current++, name: '', fee: '', rate: '' }]); compare.reset() }}>
            Add provider
          </Button>
        </div>
        <ErrorBox error={compare.error} />
      </form>
      {result && <Results data={result} />}
    </Card>
  )
}

function Results({ data }: { data: Comparison }) {
  const { to_currency: to } = data
  return (
    <div className="mt-5" aria-live="polite">
      <ol className="flex flex-col gap-2">
        {data.results.map((r, i) => {
          const best = Number(r.less_than_best) === 0
          return (
            <li key={i} className={`flex flex-wrap justify-between gap-x-6 gap-y-1 rounded-lg border px-4 py-3 ${best ? 'border-brand-600 bg-brand-50' : 'border-slate-200'}`}>
              <div>
                <p className="font-medium text-slate-900">
                  {r.name} {best && <span className="text-sm text-brand-700">· Most money arrives</span>}
                </p>
                <p className="text-sm text-slate-500">
                  {Number(r.total_cost) > 0
                    ? `Really costs ${formatMoney(r.total_cost, to)} (${r.total_cost_percent}%), fee and rate together`
                    : 'At or better than the market rate'}
                </p>
              </div>
              <div className="sm:text-right">
                <p className="text-lg font-semibold">{formatMoney(r.received, to)}</p>
                {!best && <p className="text-sm text-amber-700">{formatMoney(r.less_than_best, to)} less</p>}
              </div>
            </li>
          )
        })}
      </ol>
      <p className="mt-3 text-xs text-slate-500">
        At the market rate with no fee, {formatMoney(data.market_amount, to)} would arrive. Fees are taken out of the amount you send.
      </p>
    </div>
  )
}
