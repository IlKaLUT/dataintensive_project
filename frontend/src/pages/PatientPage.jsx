import { myPrescriptions } from '../api/prescriptions'
import PrescriptionCard from '../components/PrescriptionCard'
import Spinner from '../components/Spinner'
import { useAuth } from '../auth/context'
import { useFetch } from '../hooks/useFetch'

export default function PatientPage() {
  const { user } = useAuth()
  const { data, loading, error, reload } = useFetch(myPrescriptions)

  if (loading) return <Spinner label="Loading prescriptions…" />

  const prescriptions = Array.isArray(data) ? [...data].reverse() : []
  const notPatient = user && user.role !== 'patient'

  return (
    <section>
      <div className="page-head">
        <div>
          <h1>My prescriptions</h1>
          <p className="muted">
            Hello{user?.name ? `, ${user.name}` : ''}. Your prescriptions, newest first.
          </p>
        </div>
        <button type="button" className="btn btn--ghost btn--sm" onClick={reload}>
          Refresh
        </button>
      </div>

      {notPatient && (
        <div className="note note--ok" role="status">
          Signed in as <strong>{user.role}</strong> — this list shows prescriptions where you are
          the patient, so it is likely empty for your account.
        </div>
      )}

      {error ? (
        <div className="note note--error" role="alert">
          Could not load prescriptions: {String(error?.detail ?? error)}
        </div>
      ) : prescriptions.length === 0 ? (
        <div className="empty">No prescriptions yet. They will appear here once a doctor issues one.</div>
      ) : (
        <div className="card-grid">
          {prescriptions.map((p) => (
            <PrescriptionCard key={p.id} prescription={p} detailTo={`/medications/${p.id}`} />
          ))}
        </div>
      )}
    </section>
  )
}
