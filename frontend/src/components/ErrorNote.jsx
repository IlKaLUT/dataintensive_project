import { formatApiError } from '../api/client'

export default function ErrorNote({ error }) {
  if (!error) return null
  return (
    <div className="note note--error" role="alert">
      {formatApiError(error)}
    </div>
  )
}
