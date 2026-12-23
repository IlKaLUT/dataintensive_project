import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { ApiError, formatApiError } from '../api/client'
import { register } from '../api/auth'
import { homeForRole, useAuth } from '../auth/context'
import ErrorNote from '../components/ErrorNote'
import Field from '../components/Field'

function validate({ name, email, password }) {
  const errors = {}
  if (name.trim().length < 3 || name.trim().length > 50) {
    errors.name = 'Name must be 3–50 characters.'
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
    errors.email = 'Enter a valid email address.'
  }
  if (password.length < 8 || password.length > 64) {
    errors.password = 'Password must be 8–64 characters.'
  }
  return errors
}

function messageFor(err) {
  if (err instanceof ApiError) {
    if (err.status === 409) return 'That email is already registered.'
    if (err.status === 0) return err.detail
  }
  return formatApiError(err)
}

export default function RegisterPage() {
  const { user, booting, applyToken } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  if (!booting && user) return <Navigate to={homeForRole(user.role)} replace />

  function set(field, value) {
    setForm((f) => ({ ...f, [field]: value }))
    setErrors((e) => ({ ...e, [field]: undefined }))
  }

  async function onSubmit(e) {
    e.preventDefault()
    const validation = validate(form)
    setErrors(validation)
    if (Object.keys(validation).length > 0) return
    setBusy(true)
    setError(null)
    try {
      const { access_token } = await register({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
      })
      const u = applyToken(access_token)
      navigate(homeForRole(u?.role), { replace: true })
    } catch (err) {
      setError(messageFor(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth-page">
      <div className="card auth-card">
        <h1>Create account</h1>
        <p className="muted">New accounts are patient accounts.</p>
        <ErrorNote error={error} />
        <form onSubmit={onSubmit} noValidate>
          <Field
            id="reg-name"
            label="Full name"
            type="text"
            autoComplete="name"
            required
            value={form.name}
            error={errors.name}
            onChange={(e) => set('name', e.target.value)}
          />
          <Field
            id="reg-email"
            label="Email"
            type="email"
            autoComplete="email"
            required
            value={form.email}
            error={errors.email}
            onChange={(e) => set('email', e.target.value)}
          />
          <Field
            id="reg-password"
            label="Password"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            maxLength={64}
            value={form.password}
            error={errors.password}
            onChange={(e) => set('password', e.target.value)}
          />
          <button type="submit" className="btn btn--full" disabled={busy}>
            {busy ? 'Creating account…' : 'Register'}
          </button>
        </form>
        <p className="auth-switch">
          Already have an account? <a href="/login">Log in</a>
        </p>
      </div>
    </section>
  )
}
