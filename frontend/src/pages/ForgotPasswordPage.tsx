import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { api } from '../api/client'
import { AuthCard } from '../components/AuthCard'
import { Button, ErrorBox, Field, inputClass } from '../components/ui'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      await api('/auth/forgot-password', { method: 'POST', body: JSON.stringify({ email }) })
      setSent(true)
    } catch (err) {
      setError(err)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthCard
      title="Forgot your password?"
      footer={<Link to="/login" className="font-medium text-brand-600 hover:underline">Back to log in</Link>}
    >
      {sent ? (
        <p role="status" className="text-sm text-slate-600">
          If <strong className="font-medium text-slate-900">{email}</strong> has an account, we've emailed it a link to
          choose a new password. The link works for 30 minutes. Check your spam folder if you don't see it.
        </p>
      ) : (
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <p className="text-sm text-slate-600">Enter your email and we'll send you a link to choose a new one.</p>
          <Field label="Email" htmlFor="email">
            <input id="email" type="email" required autoComplete="email" className={inputClass}
              value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <ErrorBox error={error} />
          <Button type="submit" disabled={submitting}>{submitting ? 'Sending…' : 'Send reset link'}</Button>
        </form>
      )}
    </AuthCard>
  )
}
