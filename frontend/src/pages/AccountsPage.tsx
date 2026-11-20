import { useState, type FormEvent } from 'react'
import { useAccounts, useCreateAccount, useCurrencies, useDeleteAccount, useMe } from '../api/hooks'
import type { Account } from '../api/types'
import { Button, Card, EmptyState, ErrorBox, Field, inputClass, Loading, PageHeader } from '../components/ui'
import { totalBalance } from '../lib/accounts'
import { formatMoney } from '../lib/format'

export function AccountsPage() {
  const me = useMe()
  const accounts = useAccounts()
  const deleteAccount = useDeleteAccount()

  function handleDelete(account: Account) {
    const ok = window.confirm(
      `Delete "${account.name}" and ALL its transactions? This can't be undone.`,
    )
    if (ok) deleteAccount.mutate(account.id)
  }

  const list = accounts.data ?? []
  const local = me.data?.local_currency ?? 'CAD'
  const home = me.data?.home_currency ?? 'SAR'

  return (
    <>
      <PageHeader title="Accounts" subtitle="Where your money lives: bank accounts at home and here, cash, cards." />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="flex flex-col gap-4 lg:col-span-2">
          {accounts.isPending && <Loading />}
          <ErrorBox error={accounts.error ?? deleteAccount.error} />

          {accounts.isSuccess && list.length === 0 && (
            <EmptyState title="No accounts yet">
              Add your first account with the form. For example, your Saudi bank in SAR and your Canadian bank in CAD.
            </EmptyState>
          )}

          {list.length > 0 && (
            <Card className="flex flex-wrap gap-x-8 gap-y-2 bg-brand-50">
              <div>
                <p className="text-sm text-slate-600">Total in {local}</p>
                <p className="text-xl font-semibold">{formatMoney(totalBalance(list, 'balance_local'), local)}</p>
              </div>
              <div>
                <p className="text-sm text-slate-600">Total in {home}</p>
                <p className="text-xl font-semibold">{formatMoney(totalBalance(list, 'balance_home'), home)}</p>
              </div>
            </Card>
          )}

          {list.map((account) => (
            <Card key={account.id} className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="font-medium text-slate-900">{account.name}</p>
                <p className="text-sm text-slate-500">{account.currency} account</p>
              </div>
              <div className="flex items-center gap-4">
                <div className="text-right">
                  <p className="text-lg font-semibold">{formatMoney(account.balance, account.currency)}</p>
                  <p className="text-sm text-slate-500">
                    {account.currency !== home && <>≈ {formatMoney(account.balance_home, home)}</>}
                    {account.currency !== home && account.currency !== local && ' · '}
                    {account.currency !== local && <>≈ {formatMoney(account.balance_local, local)}</>}
                  </p>
                </div>
                <Button variant="danger" onClick={() => handleDelete(account)} aria-label={`Delete ${account.name}`}>
                  Delete
                </Button>
              </div>
            </Card>
          ))}
        </div>

        <NewAccountForm defaultCurrency={home} />
      </div>
    </>
  )
}

function NewAccountForm({ defaultCurrency }: { defaultCurrency: string }) {
  const currencies = useCurrencies()
  const createAccount = useCreateAccount()
  const [name, setName] = useState('')
  const [currency, setCurrency] = useState<string | null>(null)
  const [opening, setOpening] = useState('')

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    createAccount.mutate(
      { name, currency: currency ?? defaultCurrency, opening_balance: opening || '0' },
      {
        onSuccess: () => {
          setName('')
          setOpening('')
        },
      },
    )
  }

  return (
    <Card className="h-fit">
      <h2 className="mb-4 font-semibold text-slate-900">Add an account</h2>
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <Field label="Name" htmlFor="account-name">
          <input id="account-name" required maxLength={100} placeholder="e.g. Al Rajhi, RBC chequing"
            className={inputClass} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Currency" htmlFor="account-currency">
          <select id="account-currency" className={inputClass} value={currency ?? defaultCurrency}
            onChange={(e) => setCurrency(e.target.value)}>
            {(currencies.data ?? [defaultCurrency]).map((c) => <option key={c}>{c}</option>)}
          </select>
        </Field>
        <Field label="Current balance" htmlFor="account-opening">
          <input id="account-opening" type="number" step="0.01" inputMode="decimal" placeholder="0.00"
            className={inputClass} value={opening} onChange={(e) => setOpening(e.target.value)} />
        </Field>
        <ErrorBox error={createAccount.error} />
        <Button type="submit" disabled={createAccount.isPending}>
          {createAccount.isPending ? 'Adding…' : 'Add account'}
        </Button>
      </form>
    </Card>
  )
}
