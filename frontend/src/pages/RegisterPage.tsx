import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { useCurrencies } from '../api/hooks'
import { useAuth } from '../auth/context'
import { AuthCard } from '../components/AuthCard'
import { Button, ErrorBox, Field, inputClass } from '../components/ui'

export function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const currencies = useCurrencies()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [homeCurrency, setHomeCurrency] = useState('SAR')
  const [localCurrency, setLocalCurrency] = useState('CAD')
  const [error, setError] = useState<unknown>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (homeCurrency === localCurrency) {
      setError(new Error('Pick two different currencies, otherwise there is nothing to convert.'))
      return
    }
    setSubmitting(true)
    try {
      await register({ email, password, home_currency: homeCurrency, local_currency: localCurrency })
      // The dashboard shows new users a "Add an account" welcome screen.
      navigate('/', { replace: true })
    } catch (err) {
      setError(err)
    } finally {
      setSubmitting(false)
    }
  }

  const options = currencies.data ?? ['SAR', 'CAD']

  return (
    <AuthCard
      title="Create your account"
      footer={
        <>
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-brand-600 hover:underline">
            Log in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <Field label="Email" htmlFor="email">
          <input id="email" type="email" required autoComplete="email" className={inputClass}
            value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password (at least 8 characters)" htmlFor="password">
          <input id="password" type="password" required minLength={8} maxLength={128}
            autoComplete="new-password" className={inputClass}
            value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Home currency" htmlFor="home">
            <select id="home" className={inputClass} value={homeCurrency}
              onChange={(e) => setHomeCurrency(e.target.value)}>
              {options.map((c) => <option key={c}>{c}</option>)}
            </select>
          </Field>
          <Field label="Spending currency" htmlFor="local">
            <select id="local" className={inputClass} value={localCurrency}
              onChange={(e) => setLocalCurrency(e.target.value)}>
              {options.map((c) => <option key={c}>{c}</option>)}
            </select>
          </Field>
        </div>
        <p className="text-xs text-slate-500">
          Home = the currency your money comes from. Spending = the currency where you study.
        </p>
        <ErrorBox error={error} />
        <Button type="submit" disabled={submitting}>
          {submitting ? 'Creating account…' : 'Create account'}
        </Button>
      </form>
    </AuthCard>
  )
}
