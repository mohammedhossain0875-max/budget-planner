import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useAccounts, useConversion, useCreateTransfer, useDeleteTransfer, useTransfers } from '../api/hooks'
import type { Account, Transfer } from '../api/types'
import { Button, Card, EmptyState, ErrorBox, Field, inputClass, Loading, PageHeader } from '../components/ui'
import { formatDate, formatMoney, fromCents, toCents, todayISO } from '../lib/format'

export function TransfersPage() {
  const accounts = useAccounts()
  const transfers = useTransfers()
  const list = accounts.data ?? []

  return (
    <>
      <PageHeader
        title="Transfers"
        subtitle="Moving your own money between accounts. Not counted as spending or income, but fees are."
      />
      {accounts.isPending && <Loading />}
      {accounts.isSuccess && list.length < 2 ? (
        <EmptyState title="You need at least two accounts to make a transfer">
          For example, your bank at home and your bank here.{' '}
          <Link to="/accounts" className="text-brand-600 underline">Go to Accounts</Link>
          <br />
          Just want to convert an amount? <Link to="/rates" className="text-brand-600 underline">Go to Rates</Link>
        </EmptyState>
      ) : (
        list.length >= 2 && (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="flex min-w-0 flex-col gap-4 lg:col-span-2">
              <ErrorBox error={transfers.error} />
              {transfers.isPending ? <Loading /> : <TransferList transfers={transfers.data ?? []} />}
            </div>
            <NewTransferForm accounts={list} />
          </div>
        )
      )}
    </>
  )
}

function TransferList({ transfers }: { transfers: Transfer[] }) {
  const deleteTransfer = useDeleteTransfer()
  if (transfers.length === 0) {
    return <EmptyState title="No transfers yet">Record money you moved, e.g. from your Saudi account to your Canadian one.</EmptyState>
  }
  return (
    <>
      <ErrorBox error={deleteTransfer.error} />
      {transfers.map((t) => {
        const costly = Number(t.rate_cost) > 0
        return (
          <Card key={t.id}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="font-medium text-slate-900">
                  {t.from_account_name} <span aria-hidden>→</span><span className="sr-only">to</span> {t.to_account_name}
                </p>
                <p className="text-sm text-slate-500">
                  {formatDate(t.occurred_on)}{t.note && ` · ${t.note}`}
                </p>
              </div>
              <Button variant="danger" className="px-2 py-1"
                aria-label={`Delete transfer from ${t.from_account_name} to ${t.to_account_name} on ${t.occurred_on}`}
                onClick={() =>
                  window.confirm('Delete this transfer? Both sides and any fee will be removed.') &&
                  deleteTransfer.mutate(t.id)
                }>
                Delete
              </Button>
            </div>

            <p className="mt-3 text-lg font-semibold">
              {formatMoney(t.amount_sent, t.currency_sent)} <span className="text-slate-400">→</span>{' '}
              {formatMoney(t.amount_received, t.currency_received)}
            </p>

            <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
              <div>
                <dt className="text-slate-500">Your rate</dt>
                <dd>1 {t.currency_sent} = {Number(t.effective_rate).toFixed(4)} {t.currency_received}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Market rate that day</dt>
                <dd>1 {t.currency_sent} = {Number(t.market_rate).toFixed(4)} {t.currency_received}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Cost of the bank's rate</dt>
                <dd className={costly ? 'font-medium text-amber-700' : 'text-brand-600'}>
                  {costly
                    ? `${formatMoney(t.rate_cost, t.currency_received)} (${t.rate_cost_percent}%)`
                    : 'None, at or better than market'}
                </dd>
              </div>
              {Number(t.fee) > 0 && (
                <div>
                  <dt className="text-slate-500">Fee</dt>
                  <dd className="font-medium text-amber-700">{formatMoney(t.fee, t.currency_sent)}</dd>
                </div>
              )}
            </dl>
          </Card>
        )
      })}
    </>
  )
}

function NewTransferForm({ accounts }: { accounts: Account[] }) {
  const createTransfer = useCreateTransfer()
  const [fromId, setFromId] = useState(accounts[0].id)
  const [toId, setToId] = useState(accounts[1].id)
  const [sent, setSent] = useState('')
  // Decision 25: pre-filled with the market estimate until you type what actually arrived.
  const [received, setReceived] = useState('')
  const [receivedEdited, setReceivedEdited] = useState(false)
  const [fee, setFee] = useState('')
  const [date, setDate] = useState(todayISO())
  const [note, setNote] = useState('')

  const from = accounts.find((a) => a.id === fromId) ?? accounts[0]
  const to = accounts.find((a) => a.id === toId) ?? accounts.find((a) => a.id !== from.id)!
  const sameCurrency = from.currency === to.currency
  const estimate = useConversion(from.currency, to.currency, sent, date)
  const estimated = sameCurrency ? (sent || '') : (estimate.data?.converted ?? '')
  const receivedValue = receivedEdited ? received : estimated

  // How much worse than market is what you typed? (in cents, no float math)
  let rateCost: { amount: string; percent: string } | null = null
  if (receivedEdited && estimated && /^\d+(\.\d{1,2})?$/.test(received)) {
    const costCents = toCents(estimated) - toCents(received)
    if (costCents !== 0 && toCents(estimated) > 0) {
      rateCost = { amount: fromCents(costCents), percent: ((costCents / toCents(estimated)) * 100).toFixed(2) }
    }
  }

  function swap() {
    setFromId(to.id)
    setToId(from.id)
    setReceivedEdited(false)
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    createTransfer.mutate(
      {
        from_account_id: from.id,
        to_account_id: to.id,
        amount_sent: sent,
        amount_received: receivedEdited && received ? received : undefined, // else: market rate
        fee: fee || undefined,
        occurred_on: date,
        note: note.trim() || undefined,
      },
      {
        onSuccess: () => {
          setSent('')
          setReceived('')
          setReceivedEdited(false)
          setFee('')
          setNote('')
        },
      },
    )
  }

  return (
    <Card className="h-fit">
      <h2 className="mb-4 font-semibold text-slate-900">Record a transfer</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <Field label="From" htmlFor="tr-from">
          <select id="tr-from" className={inputClass} value={from.id} onChange={(e) => {
            const id = Number(e.target.value)
            setFromId(id)
            if (id === to.id) setToId(from.id) // never the same account on both sides
            setReceivedEdited(false)
          }}>
            {accounts.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.currency})</option>)}
          </select>
        </Field>
        <button type="button" onClick={swap} className="-my-2 self-center rounded-full px-3 py-1 text-sm text-brand-600 hover:bg-brand-50">
          ⇅ Swap
        </button>
        <Field label="To" htmlFor="tr-to">
          <select id="tr-to" className={inputClass} value={to.id} onChange={(e) => {
            setToId(Number(e.target.value))
            setReceivedEdited(false)
          }}>
            {accounts.filter((a) => a.id !== from.id).map((a) => <option key={a.id} value={a.id}>{a.name} ({a.currency})</option>)}
          </select>
        </Field>
        <Field label={`Amount sent (${from.currency})`} htmlFor="tr-sent">
          <input id="tr-sent" type="number" required min="0.01" step="0.01" inputMode="decimal" placeholder="0.00"
            className={inputClass} value={sent} onChange={(e) => setSent(e.target.value)} />
        </Field>
        <Field label={`Amount received (${to.currency})`} htmlFor="tr-received">
          <input id="tr-received" type="number" min="0.01" step="0.01" inputMode="decimal"
            placeholder={estimate.isFetching ? 'Getting market rate…' : '0.00'}
            className={inputClass} value={receivedValue}
            onChange={(e) => { setReceived(e.target.value); setReceivedEdited(true) }} />
        </Field>
        <div className="-mt-2 text-xs text-slate-500" aria-live="polite">
          {!sameCurrency && estimate.data && (
            <p>
              Market rate: 1 {from.currency} = {Number(estimate.data.rate).toFixed(4)} {to.currency}.{' '}
              {receivedEdited ? 'Edited to what actually arrived.' : 'Change it to what actually arrived in your account.'}
            </p>
          )}
          {rateCost && Number(rateCost.amount) > 0 && (
            <p className="mt-1 font-medium text-amber-700">
              The bank's rate costs you {formatMoney(rateCost.amount, to.currency)} ({rateCost.percent}%)
            </p>
          )}
          <ErrorBox error={estimate.error} />
        </div>
        <Field label={`Fee charged (${from.currency}, optional)`} htmlFor="tr-fee">
          <input id="tr-fee" type="number" min="0" step="0.01" inputMode="decimal" placeholder="0.00"
            className={inputClass} value={fee} onChange={(e) => setFee(e.target.value)} />
        </Field>
        <Field label="Date" htmlFor="tr-date">
          <input id="tr-date" type="date" required max={todayISO()} className={inputClass}
            value={date} onChange={(e) => { setDate(e.target.value); setReceivedEdited(false) }} />
        </Field>
        <Field label="Note (optional)" htmlFor="tr-note">
          <input id="tr-note" maxLength={255} placeholder="e.g. Tuition money from home" className={inputClass}
            value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        <ErrorBox error={createTransfer.error} />
        <Button type="submit" disabled={createTransfer.isPending}>
          {createTransfer.isPending ? 'Saving…' : 'Record transfer'}
        </Button>
      </form>
    </Card>
  )
}
