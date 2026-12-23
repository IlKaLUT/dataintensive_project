import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/context'
import Spinner from './Spinner'

export default function RequireAuth({ roles }) {
  const { user, booting } = useAuth()
  const location = useLocation()

  if (booting) return <Spinner label="Restoring session…" />
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />
  return <Outlet />
}
