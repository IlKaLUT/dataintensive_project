import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <section className="empty">
      <h1>404</h1>
      <p>That page does not exist.</p>
      <p>
        <Link to="/">Back home</Link>
      </p>
    </section>
  )
}
