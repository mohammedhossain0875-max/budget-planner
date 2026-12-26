import { useState } from 'react'
import { useConversion, useCurrencies, useMe } from '../api/hooks'
import type { User } from '../api/types'
import { AlertsCard } from '../components/AlertsCard'
import { CompareCard } from '../components/CompareCard'
import { RateHistoryCard } from '../components/RateHistoryCard'
import { Button, Card, EmptyState, ErrorBox, Field, inputClass, Loading, PageHeader } from '../components/ui'
import { formatMoney, todayISO } from '../lib/format'

export function RatesPage() {
  const me = useMe()
  return (
    <>
      <PageHeader title="Rates" subtitle="Convert, compare providers, and see how the rate has moved. No accounts needed." />
      <ErrorBox error={me.error} />
      {me.isPending && <Loading />}
      {me.data && <Rates user={me.data} />}
    </>
  )
}

function Rates({ user }: { user: User }) {
  const [amount, setAmount] = useState('1000')
  const [from, setFrom] = useState(user.home_currency)
  const [to, setTo] = useState(user.local_currency)

  function swap() {
    setFrom(to)
    setTo(from)
  }

  return (
    <>
      <Card className="mb-6">
        <h2 className="mb-4 font-semibold text-slate-900">Converter</h2>
        <div className="grid items-end gap-4 sm:grid-cols-[2fr_1fr_auto_1fr]">
          <Field label="Amount" htmlFor="rate-amount">
            <input id="rate-amount" type="number" min="0.01" step="0.01" inputMode="decimal" placeholder="0.00"
              className={inputClass} value={amount} onChange={(e) => setAmount(e.target.value)} />
          </Field>
          <CurrencySelect id="rate-from" label="From" value={from} onChange={setFrom} />
          <Button variant="secondary" onClick={swap} aria-label="Swap currencies">⇄</Button>
          <CurrencySelect id="rate-to" label="To" value={to} onChange={setTo} />
        </div>
        {from !== to && <Result amount={amount} from={from} to={to} />}
      </Card>
      {from === to ? (
        <EmptyState title="Pick two different currencies" />
      ) : (
        // The key starts these fresh when the currencies change, since rates for one pair mean nothing for another.
        <div key={`${from}-${to}`}>
          <CompareCard amount={amount} from={from} to={to} />
          <RateHistoryCard from={from} to={to} />
          <AlertsCard from={from} to={to} />
        </div>
      )}
    </>
  )
}

function CurrencySelect({ id, label, value, onChange }: {
  id: string
  label: string
  value: string
  onChange: (currency: string) => void
}) {
  const currencies = useCurrencies()
  return (
    <Field label={label} htmlFor={id}>
      <select id={id} className={inputClass} value={value} onChange={(e) => onChange(e.target.value)}>
        {(currencies.data ?? [value]).map((c) => <option key={c}>{c}</option>)}
      </select>
    </Field>
  )
}

function Result({ amount, from, to }: { amount: string; from: string; to: string }) {
  const conversion = useConversion(from, to, amount, todayISO())
  const data = conversion.data
  return (
    <div className="mt-5" aria-live="polite">
      <ErrorBox error={conversion.error} />
      {conversion.isLoading && <p className="text-sm text-slate-500">Converting…</p>}
      {data && (
        <>
          <p className="text-sm text-slate-500">{formatMoney(data.amount, from)} is about</p>
          <p className="text-3xl font-semibold text-brand-600">{formatMoney(data.converted, to)}</p>
          <p className="mt-1 text-sm text-slate-500">
            1 {from} = {Number(data.rate).toFixed(4)} {to} · latest market rate
          </p>
        </>
      )}
      {!data && !conversion.isLoading && !conversion.error && (
        <p className="text-sm text-slate-500">Enter an amount above 0, with up to 2 decimals.</p>
      )}
    </div>
  )
}
