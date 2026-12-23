import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getPrescription } from '../api/prescriptions'
import { formatDate } from '../components/format'
import Spinner from '../components/Spinner'
import StatusBadge from '../components/StatusBadge'

export default function PrescriptionDetailPage() {
  const { id } = useParams()
  const [state, setState] = useState({ id, prescription: null, loading: true, error: null })

  useEffect(() => {
    let alive = true
    getPrescription(id).then(
      (p) => alive && setState({ id, prescription: p, loading: false, error: null }),
      (err) => alive && setState({ id, prescription: null, loading: false, error: err }),
    )
    return () => {
      alive = false
    }
  }, [id])

  const stale = state.id !== id
  if (stale || state.loading) return <Spinner label="Loading prescription…" />

  if (state.error) {
    const status = state.error?.status
    return (
      <div className="empty">
        {status === 404
          ? 'Prescription not found, or you do not have access to it.'
          : `Could not load prescription: ${String(state.error?.detail ?? state.error)}`}
        <p>
          <Link to="/">Back home</Link>
        </p>
      </div>
    )
  }

  const p = state.prescription
  const refillsLeft = Math.max(0, p.refills_allowed - p.refills_used)

  return (
    <section>
      <p>
        <Link to="/" className="back-link">
          ← Back
        </Link>
      </p>
      <div className="card detail-card">
        <header className="prescription-card__head">
          <h1>{p.drug_name}</h1>
          <StatusBadge status={p.status} />
        </header>
        <p className="prescription-card__dosage">{p.dosage}</p>
        <dl className="facts facts--wide">
          <div>
            <dt>Prescribed by</dt>
            <dd>{p.doctor_name}</dd>
          </div>
          <div>
            <dt>Issued</dt>
            <dd>{formatDate(p.issued_at)}</dd>
          </div>
          <div>
            <dt>Expires</dt>
            <dd>{formatDate(p.expires_at)}</dd>
          </div>
          <div>
            <dt>Quantity</dt>
            <dd>{p.quantity}</dd>
          </div>
          <div>
            <dt>Refills used</dt>
            <dd>
              {p.refills_used} of {p.refills_allowed}
            </dd>
          </div>
          <div>
            <dt>Refills remaining</dt>
            <dd>{refillsLeft}</dd>
          </div>
        </dl>
      </div>
    </section>
  )
}
