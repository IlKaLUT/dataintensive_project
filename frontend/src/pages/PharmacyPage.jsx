import { useState } from 'react'
import { ApiError, formatApiError } from '../api/client'
import { dispensePrescription, fillablePrescriptions } from '../api/prescriptions'
import ErrorNote from '../components/ErrorNote'
import Field from '../components/Field'
import { formatDateTime } from '../components/format'
import PrescriptionCard from '../components/PrescriptionCard'
import Spinner from '../components/Spinner'

export default function PharmacyPage() {
  const [email, setEmail] = useState('')
  const [list, setList] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [rowErrors, setRowErrors] = useState({})
  const [dispensingId, setDispensingId] = useState(null)
  const [confirmation, setConfirmation] = useState(null)

  async function loadList(address, { quiet = false } = {}) {
    if (!quiet) {
      setLoading(true)
      setList(null)
      setConfirmation(null)
      setRowErrors({})
    }
    setError(null)
    try {
      const data = await fillablePrescriptions(address)
      if (!Array.isArray(data)) {
        throw new ApiError(502, 'Fill lookup returned an unexpected response.')
      }
      setList(data)
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setError(`No user found with email “${address}”.`)
      } else {
        setError(formatApiError(err))
      }
      if (!quiet) setList([])
    } finally {
      if (!quiet) setLoading(false)
    }
  }

  function onLookup(e) {
    e.preventDefault()
    loadList(email.trim())
  }

  async function onDispense(p) {
    setDispensingId(p.id)
    setRowErrors((r) => ({ ...r, [p.id]: null }))
    setConfirmation(null)
    try {
      const refill = await dispensePrescription(p.id)
      setConfirmation(
        `Refill #${refill.refill_number} of ${p.drug_name} dispensed at ${formatDateTime(refill.dispensed_at)}.`,
      )
      await loadList(email.trim(), { quiet: true })
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setRowErrors((r) => ({
          ...r,
          [p.id]: 'Cannot dispense: expired, out of refills, or already completed.',
        }))
      } else {
        setRowErrors((r) => ({ ...r, [p.id]: formatApiError(err) }))
      }
    } finally {
      setDispensingId(null)
    }
  }

  return (
    <section>
      <div className="page-head">
        <div>
          <h1>Dispense</h1>
          <p className="muted">Look up a patient by email to see their dispensable prescriptions.</p>
        </div>
      </div>

      <form className="lookup-form" onSubmit={onLookup} noValidate>
        <Field
          id="fill-email"
          label="Patient email"
          type="email"
          placeholder="patient1@demo.example"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <button type="submit" className="btn" disabled={loading || !email.trim()}>
          {loading ? 'Searching…' : 'Find prescriptions'}
        </button>
      </form>

      <ErrorNote error={error} />
      {confirmation && (
        <div className="note note--ok" role="status">
          {confirmation}
        </div>
      )}

      {loading && <Spinner label="Searching prescriptions…" />}

      {list !== null && !loading && (
        list.length === 0 ? (
          <div className="empty">
            No dispensable prescriptions for this patient (nothing active with refills remaining).
          </div>
        ) : (
          <div className="card-grid">
            {list.map((p) => (
              <PrescriptionCard
                key={p.id}
                prescription={p}
                actions={
                  <span className="dispense-block">
                    <button
                      type="button"
                      className="btn btn--sm"
                      disabled={dispensingId === p.id}
                      onClick={() => onDispense(p)}
                    >
                      {dispensingId === p.id ? 'Dispensing…' : 'Dispense refill'}
                    </button>
                    {rowErrors[p.id] && <span className="field__error">{rowErrors[p.id]}</span>}
                  </span>
                }
              />
            ))}
          </div>
        )
      )}
    </section>
  )
}
