import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/context'

const linksByRole = {
  patient: [{ to: '/medications', label: 'My prescriptions' }],
  doctor: [{ to: '/doctor', label: 'Doctor workspace' }],
  pharmacy: [{ to: '/pharmacy', label: 'Dispense' }],
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const links = user ? (linksByRole[user.role] ?? []) : []

  function onLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="shell">
      <header className="topbar">
        <div className="topbar__inner">
          <NavLink to="/" className="brand">
            Med<span>Scripts</span>
          </NavLink>
          {links.length > 0 && (
            <nav className="nav">
              {links.map((l) => (
                <NavLink key={l.to} to={l.to} className="nav__link">
                  {l.label}
                </NavLink>
              ))}
            </nav>
          )}
          <div className="topbar__user">
            {user ? (
              <>
                <span className="user-chip">
                  <strong>{user.name ?? '…'}</strong>
                  <small>{user.role}</small>
                </span>
                <button type="button" className="btn btn--ghost btn--sm" onClick={onLogout}>
                  Log out
                </button>
              </>
            ) : (
              <NavLink to="/login" className="btn btn--ghost btn--sm">
                Log in
              </NavLink>
            )}
          </div>
        </div>
      </header>
      <main className="main">
        <div className="container">
          <Outlet />
        </div>
      </main>
      <footer className="footer">
        MedScripts — exercise in data-intensive systems. Not for real medical use.
      </footer>
    </div>
  )
}
