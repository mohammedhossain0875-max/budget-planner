import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { api } from '../api/client'
import { useAuth } from '../auth/context'
import { AuthCard } from '../components/AuthCard'
import { Button, ErrorBox, Field, inputClass } from '../components/ui'

/** Opened from the email link: /reset-password#token=... */
export function ResetPasswordPage() {
  const { logout } = useAuth()
  const navigate = useNavigate()
  const { hash } = useLocation()
  const token = new URLSearchParams(hash.slice(1)).get('token')
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    if (password !== repeat) {
      setError(new Error("The two passwords don't match."))
      return
    }
    setSubmitting(true)
    try {
      await api('/auth/reset-password', { method: 'POST', body: JSON.stringify({ token, password }) })
      logout() // the reset ended every login, including one in this browser
      navigate('/login', { replace: true, state: { message: 'Password changed. Log in with your new one.' } })
    } catch (err) {
      setError(err)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthCard
      title="Choose a new password"
      footer={<Link to="/forgot-password" className="font-medium text-brand-600 hover:underline">Ask for a new link</Link>}
    >
      {token ? (
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <Field label="New password (at least 8 characters)" htmlFor="password">
            <input id="password" type="password" required minLength={8} maxLength={128} autoComplete="new-password"
              className={inputClass} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <Field label="Type it again" htmlFor="repeat">
            <input id="repeat" type="password" required autoComplete="new-password"
              className={inputClass} value={repeat} onChange={(e) => setRepeat(e.target.value)} />
          </Field>
          <ErrorBox error={error} />
          <Button type="submit" disabled={submitting}>{submitting ? 'Saving…' : 'Change password'}</Button>
        </form>
      ) : (
        <p className="text-sm text-slate-600">This link is incomplete. Open it from the email again, or ask for a new one.</p>
      )}
    </AuthCard>
  )
}
