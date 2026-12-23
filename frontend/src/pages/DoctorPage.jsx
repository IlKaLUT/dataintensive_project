import { useState } from 'react'
import { ApiError, formatApiError } from '../api/client'
import {
  createPrescription,
  issuedPrescriptions,
  patientPrescriptions,
} from '../api/prescriptions'
import { lookupUser } from '../api/users'
import { useAuth } from '../auth/context'
import ErrorNote from '../components/ErrorNote'
import Field from '../components/Field'
import PrescriptionCard from '../components/PrescriptionCard'
import Spinner from '../components/Spinner'
import { useFetch } from '../hooks/useFetch'

function IssuedTab() {
  const { data, loading, error, reload } = useFetch(issuedPrescriptions)

  if (loading) return <Spinner label="Loading issued prescriptions…" />
  if (error) return <ErrorNote error={error} />

  const prescriptions = Array.isArray(data) ? [...data].reverse() : []
  if (prescriptions.length === 0) {
    return <div className="empty">You have not issued any prescriptions yet.</div>
  }
  return (
    <>
      <div className="list-toolbar">
        <span className="muted">
          {prescriptions.length} prescription{prescriptions.length === 1 ? '' : 's'} issued
        </span>
        <button type="button" className="btn btn--ghost btn--sm" onClick={reload}>
          Refresh
        </button>
      </div>
      <div className="card-grid">
        {prescriptions.map((p) => (
          <PrescriptionCard key={p.id} prescription={p} detailTo={`/medications/${p.id}`} />
        ))}
      </div>
    </>
  )
}

function LookupTab() {
  const { user } = useAuth()
  const [email, setEmail] = useState('')
  const [patient, setPatient] = useState(null)
  const [prescriptions, setPrescriptions] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  async function onLookup(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setPatient(null)
    setPrescriptions(null)
    try {
      const u = await lookupUser(email.trim())
      if (!u?.id) throw new ApiError(502, 'User lookup returned an unexpected response.')
      setPatient(u)
      const list = await patientPrescriptions(u.id)
      setPrescriptions(Array.isArray(list) ? list : [])
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setError(`No user found with email “${email.trim()}”.`)
      } else {
        setError(formatApiError(err))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <section>
      <form className="lookup-form" onSubmit={onLookup} noValidate>
        <Field
          id="lookup-email"
          label="Patient email"
          type="email"
          placeholder="patient1@demo.example"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <button type="submit" className="btn" disabled={busy || !email.trim()}>
          {busy ? 'Looking up…' : 'Look up patient'}
        </button>
      </form>
      <ErrorNote error={error} />
      {patient && (
        <div className="card patient-summary">
          <div>
            <h3>{patient.name}</h3>
            <p className="muted">
              {patient.email} · role: {patient.role}
            </p>
          </div>
        </div>
      )}
      {prescriptions !== null &&
        (prescriptions.length === 0 ? (
          <div className="empty">No prescriptions on file for this patient.</div>
        ) : (
          <div className="card-grid">
            {[...prescriptions].reverse().map((p) => (
              <PrescriptionCard key={p.id} prescription={p} detailTo={`/medications/${p.id}`} />
            ))}
          </div>
        ))}
      {user && prescriptions !== null && prescriptions.length > 0 && (
        <p className="muted list-note">
          Showing {prescriptions.length} prescription{prescriptions.length === 1 ? '' : 's'}, newest
          first.
        </p>
      )}
    </section>
  )
}

const EMPTY_FORM = {
  drug_name: '',
  dosage: '',
  quantity: '',
  refills_allowed: '',
  expires_at: '',
}

function NewPrescriptionTab() {
  const [email, setEmail] = useState('')
  const [patient, setPatient] = useState(null)
  const [lookupBusy, setLookupBusy] = useState(false)
  const [lookupError, setLookupError] = useState(null)

  const [form, setForm] = useState(EMPTY_FORM)
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [created, setCreated] = useState(null)

  function set(field, value) {
    setForm((f) => ({ ...f, [field]: value }))
    setErrors((e) => ({ ...e, [field]: undefined }))
  }

  async function onLookup(e) {
    e.preventDefault()
    setLookupBusy(true)
    setLookupError(null)
    setPatient(null)
    setCreated(null)
    try {
      const u = await lookupUser(email.trim())
      if (!u?.id) throw new ApiError(502, 'User lookup returned an unexpected response.')
      if (u.role !== 'patient') {
        setLookupError(`“${u.name}” is a ${u.role}, not a patient.`)
        return
      }
      setPatient(u)
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setLookupError(`No user found with email “${email.trim()}”.`)
      } else {
        setLookupError(formatApiError(err))
      }
    } finally {
      setLookupBusy(false)
    }
  }

  async function onSubmit(e) {
    e.preventDefault()
    const validation = {}
    if (!form.drug_name.trim()) validation.drug_name = 'Drug name is required.'
    if (!form.dosage.trim()) validation.dosage = 'Dosage is required.'
    const quantity = Number(form.quantity)
    if (!Number.isInteger(quantity) || quantity <= 0) {
      validation.quantity = 'Quantity must be a positive whole number.'
    }
    const refills = Number(form.refills_allowed)
    if (!Number.isInteger(refills) || refills < 0) {
      validation.refills_allowed = 'Refills must be 0 or more.'
    }
    setErrors(validation)
    if (Object.keys(validation).length > 0) return

    setBusy(true)
    setError(null)
    setCreated(null)
    try {
      const payload = {
        patient_id: patient.id,
        drug_name: form.drug_name.trim(),
        dosage: form.dosage.trim(),
        quantity,
        refills_allowed: refills,
      }
      if (form.expires_at) payload.expires_at = form.expires_at
      const p = await createPrescription(payload)
      setCreated(p)
      setForm(EMPTY_FORM)
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 418) setError('You cannot prescribe to yourself.')
        else if (err.status === 404) setError('That patient no longer exists.')
        else setError(formatApiError(err))
      } else {
        setError(formatApiError(err))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="stack">
      <form className="lookup-form" onSubmit={onLookup} noValidate>
        <Field
          id="new-patient-email"
          label="Step 1 — patient email"
          type="email"
          placeholder="patient1@demo.example"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <button type="submit" className="btn" disabled={lookupBusy || !email.trim()}>
          {lookupBusy ? 'Looking up…' : 'Find patient'}
        </button>
      </form>
      <ErrorNote error={lookupError} />
      {patient && (
        <div className="card patient-summary">
          <div>
            <h3>{patient.name}</h3>
            <p className="muted">{patient.email}</p>
          </div>
          <span className="pill pill--ok">selected</span>
        </div>
      )}

      {patient && (
        <form className="card form-card" onSubmit={onSubmit} noValidate>
          <h3>Step 2 — prescription details</h3>
          <ErrorNote error={error} />
          {created && (
            <div className="note note--ok" role="status">
              Prescription for <strong>{created.drug_name}</strong> created (expires{' '}
              {created.expires_at.slice(0, 10)}).
            </div>
          )}
          <Field
            id="new-drug"
            label="Drug name"
            type="text"
            required
            value={form.drug_name}
            error={errors.drug_name}
            onChange={(e) => set('drug_name', e.target.value)}
          />
          <Field
            id="new-dosage"
            label="Dosage"
            type="text"
            placeholder="e.g. 500 mg twice daily"
            required
            value={form.dosage}
            error={errors.dosage}
            onChange={(e) => set('dosage', e.target.value)}
          />
          <div className="field-row">
            <Field
              id="new-quantity"
              label="Quantity"
              type="number"
              min={1}
              step={1}
              required
              value={form.quantity}
              error={errors.quantity}
              onChange={(e) => set('quantity', e.target.value)}
            />
            <Field
              id="new-refills"
              label="Refills allowed"
              type="number"
              min={0}
              step={1}
              required
              value={form.refills_allowed}
              error={errors.refills_allowed}
              onChange={(e) => set('refills_allowed', e.target.value)}
            />
            <Field
              id="new-expires"
              label="Expires (optional)"
              type="datetime-local"
              value={form.expires_at}
              onChange={(e) => set('expires_at', e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn--full" disabled={busy}>
            {busy ? 'Creating…' : 'Create prescription'}
          </button>
        </form>
      )}
    </section>
  )
}

const TABS = [
  { id: 'issued', label: 'Issued by me' },
  { id: 'patients', label: 'Patient lookup' },
  { id: 'new', label: 'New prescription' },
]

export default function DoctorPage() {
  const { user } = useAuth()
  const [tab, setTab] = useState('issued')

  return (
    <section>
      <div className="page-head">
        <div>
          <h1>Doctor workspace</h1>
          <p className="muted">Welcome{user?.name ? `, ${user.name}` : ''}. Manage your patients.</p>
        </div>
      </div>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            className={tab === t.id ? 'tab tab--active' : 'tab'}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab === 'issued' && <IssuedTab />}
      {tab === 'patients' && <LookupTab />}
      {tab === 'new' && <NewPrescriptionTab />}
    </section>
  )
}
