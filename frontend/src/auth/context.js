import { createContext, useContext } from 'react'

export const AuthContext = createContext(null)

export function useAuth() {
  return useContext(AuthContext)
}

export function homeForRole(role) {
  if (role === 'doctor') return '/doctor'
  if (role === 'pharmacy') return '/pharmacy'
  return '/medications'
}
