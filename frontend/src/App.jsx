import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import RequireAuth from './components/RequireAuth'
import Spinner from './components/Spinner'
import { homeForRole, useAuth } from './auth/context'
import DoctorPage from './pages/DoctorPage'
import LoginPage from './pages/LoginPage'
import NotFoundPage from './pages/NotFoundPage'
import PatientPage from './pages/PatientPage'
import PharmacyPage from './pages/PharmacyPage'
import PrescriptionDetailPage from './pages/PrescriptionDetailPage'
import RegisterPage from './pages/RegisterPage'

function HomeRedirect() {
  const { user, booting } = useAuth()
  if (booting) return <Spinner label="Restoring session…" />
  if (!user) return <Navigate to="/login" replace />
  return <Navigate to={homeForRole(user.role)} replace />
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route element={<RequireAuth />}>
          <Route path="/medications" element={<PatientPage />} />
          <Route path="/medications/:id" element={<PrescriptionDetailPage />} />
          <Route element={<RequireAuth roles={['doctor']} />}>
            <Route path="/doctor" element={<DoctorPage />} />
          </Route>
          <Route element={<RequireAuth roles={['pharmacy']} />}>
            <Route path="/pharmacy" element={<PharmacyPage />} />
          </Route>
        </Route>
        <Route path="/" element={<HomeRedirect />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
