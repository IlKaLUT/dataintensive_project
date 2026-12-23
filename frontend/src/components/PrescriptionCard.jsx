import { Link } from 'react-router-dom'
import { formatDate } from './format'
import StatusBadge from './StatusBadge'

export default function PrescriptionCard({ prescription, detailTo, actions }) {
  const p = prescription
  const refillsLeft = Math.max(0, p.refills_allowed - p.refills_used)
  const pct = p.refills_allowed > 0 ? Math.round((p.refills_used / p.refills_allowed) * 100) : 0

  return (
    <article className="card prescription-card">
      <header className="prescription-card__head">
        <h3>{p.drug_name}</h3>
        <StatusBadge status={p.status} />
      </header>
      <p className="prescription-card__dosage">{p.dosage}</p>
      <dl className="facts">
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
          <dt>Refills</dt>
          <dd>
            {refillsLeft} of {p.refills_allowed} left
          </dd>
        </div>
      </dl>
      {p.refills_allowed > 0 && (
        <div className="meter" title={`${p.refills_used} of ${p.refills_allowed} refills used`}>
          <span className="meter__fill" style={{ width: `${pct}%` }} />
        </div>
      )}
      {(detailTo || actions) && (
        <footer className="prescription-card__actions">
          {detailTo && (
            <Link className="btn btn--ghost btn--sm" to={detailTo}>
              Details
            </Link>
          )}
          {actions}
        </footer>
      )}
    </article>
  )
}
