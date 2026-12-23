import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ApiError, formatApiError } from '../api/client'
import { login } from '../api/auth'
import { homeForRole, useAuth } from '../auth/context'
import ErrorNote from '../components/ErrorNote'
import Field from '../components/Field'

function messageFor(err) {
  if (err instanceof ApiError) {
    if (err.status === 401) return 'Invalid email or password.'
    if (err.status === 429) return 'Too many attempts. Wait 5 minutes and try again.'
    if (err.status === 0) return err.detail
  }
  return formatApiError(err)
}

export default function LoginPage() {
  const { user, booting, applyToken } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  if (!booting && user) return <Navigate to={homeForRole(user.role)} replace />

  async function onSubmit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const { access_token } = await login({ email: email.trim(), password })
      const u = applyToken(access_token)
      navigate(location.state?.from || homeForRole(u?.role), { replace: true })
    } catch (err) {
      setError(messageFor(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth-page">
      <div className="card auth-card">
        <h1>Log in</h1>
        <p className="muted">Welcome back. Sign in to manage prescriptions.</p>
        <ErrorNote error={error} />
        <form onSubmit={onSubmit} noValidate>
          <Field
            id="login-email"
            label="Email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <Field
            id="login-password"
            label="Password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <button type="submit" className="btn btn--full" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <p className="auth-switch">
          No account? <a href="/register">Register</a>
        </p>
        <div className="hint">
          <strong>Demo accounts</strong> (after <code>just db-seed</code>):
          <code>patient1@demo.example</code>, <code>doctor1@demo.example</code>,{' '}
          <code>pharmacy1@demo.example</code> — all share one password.
        </div>
      </div>
    </section>
  )
}
