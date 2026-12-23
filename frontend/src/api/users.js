import { api } from './client'

export function lookupUser(email) {
  return api(`/users/lookup?email=${encodeURIComponent(email)}`)
}

export function fetchMyName() {
  return api('/api/debug/me')
}
