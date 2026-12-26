import { useState, type FormEvent } from 'react'
import { useAlerts, useCreateAlert, useDeleteAlert, useMe, useReactivateAlert } from '../api/hooks'
import type { RateAlert } from '../api/types'
import { Button, Card, ErrorBox, Field, inputClass, Loading } from './ui'

/** Emails you when a rate reaches your target. Sent once, then switched off (decision 39). */
export function AlertsCard({ from, to }: { from: string; to: string }) {
  const me = useMe()
  const alerts = useAlerts()
  const create = useCreateAlert()
  const reactivate = useReactivateAlert()
  const remove = useDeleteAlert()
  const [target, setTarget] = useState('')

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    create.mutate({ from_currency: from, to_currency: to, target_rate: target }, { onSuccess: () => setTarget('') })
  }

  return (
    <Card>
      <h2 className="font-semibold text-slate-900">Rate alerts</h2>
      <p className="mt-1 text-sm text-slate-500">
        Get one email{me.data && ` at ${me.data.email}`} when the market rate reaches your target. Rates are checked once a day.
      </p>
      <form onSubmit={handleSubmit} className="mt-4 flex flex-wrap items-end gap-3">
        <Field label={`Tell me when 1 ${from} reaches (${to})`} htmlFor="alert-target">
          <input id="alert-target" type="number" required min="0.000001" step="0.000001" inputMode="decimal"
            placeholder="e.g. 0.39" className={inputClass} value={target} onChange={(e) => setTarget(e.target.value)} />
        </Field>
        <Button type="submit" disabled={create.isPending}>{create.isPending ? 'Saving…' : 'Add alert'}</Button>
      </form>
      <div className="mt-3 flex flex-col gap-2">
        <ErrorBox error={create.error} />
        <ErrorBox error={reactivate.error} />
        <ErrorBox error={alerts.error ?? remove.error} />
      </div>
      {alerts.isPending && <Loading />}
      {alerts.data && alerts.data.length > 0 && (
        <ul className="mt-4 divide-y divide-slate-100 border-t border-slate-100">
          {alerts.data.map((alert) => (
            <li key={alert.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
              <div>
                <p className="font-medium text-slate-900">{describeAlert(alert)}</p>
                <p className={alert.active ? 'text-brand-600' : 'text-slate-500'}>
                  {alert.active
                    ? 'On'
                    : `Off · emailed ${formatDay(alert.triggered_at!)} at ${Number(alert.triggered_rate).toFixed(4)}`}
                </p>
              </div>
              <div className="flex gap-1">
                {!alert.active && (
                  <Button variant="secondary" className="px-3 py-1" disabled={reactivate.isPending}
                    aria-label={`Turn on: ${describeAlert(alert)}`} onClick={() => reactivate.mutate(alert.id)}>
                    Turn on
                  </Button>
                )}
                <Button variant="danger" className="px-2 py-1" aria-label={`Delete: ${describeAlert(alert)}`}
                  onClick={() => remove.mutate(alert.id)}>
                  Delete
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

/** The date in the user's own timezone. */
function formatDay(time: string): string {
  return new Date(time).toLocaleDateString('en-CA', { year: 'numeric', month: 'short', day: 'numeric' })
}

function describeAlert(alert: RateAlert): string {
  return `1 ${alert.from_currency} ${alert.direction === 'above' ? 'rises to' : 'falls to'} ${alert.target_rate} ${alert.to_currency}`
}
