import { useCallback, useEffect, useMemo, useState } from 'react'
import { getToken, setToken } from '../api/client'
import { fetchMyName } from '../api/users'
import { AuthContext } from './context'

function decodeJwt(token) {
  try {
    const payload = token.split('.')[1]
    const base64 = payload.replace(/-/g, '+').replace(/_/g, '/')
    const json = atob(base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), '='))
    return JSON.parse(json)
  } catch {
    return null
  }
}

function claimsAreValid(claims) {
  return Boolean(claims?.sub && claims?.role && claims.exp * 1000 > Date.now())
}

function initSession() {
  const token = getToken()
  const claims = token ? decodeJwt(token) : null
  if (!claimsAreValid(claims)) {
    if (token) setToken(null)
    return { user: null, booting: false }
  }
  return { user: { id: claims.sub, role: claims.role, name: null }, booting: true }
}

async function resolveName(fallback) {
  try {
    const name = await fetchMyName()
    return typeof name === 'string' && name ? name : fallback
  } catch {
    return fallback
  }
}

const NO_SESSION = { user: null, booting: false }

export function AuthProvider({ children }) {
  const [session, setSession] = useState(initSession)

  useEffect(() => {
    if (!session.booting || !session.user) return undefined
    let alive = true
    resolveName(session.user.id).then((name) => {
      if (alive) {
        setSession((s) => (s.user ? { ...s, user: { ...s.user, name }, booting: false } : s))
      }
    })
    return () => {
      alive = false
    }
  }, [session.booting, session.user])

  const logout = useCallback(() => {
    setToken(null)
    setSession(NO_SESSION)
  }, [])

  const applyToken = useCallback((token) => {
    setToken(token)
    const claims = decodeJwt(token)
    if (!claimsAreValid(claims)) {
      setToken(null)
      setSession(NO_SESSION)
      return null
    }
    const u = { id: claims.sub, role: claims.role, name: null }
    setSession({ user: u, booting: false })
    resolveName(u.id).then((name) => {
      setSession((s) => (s.user && s.user.id === u.id ? { ...s, user: { ...s.user, name } } : s))
    })
    return u
  }, [])

  const value = useMemo(
    () => ({ user: session.user, booting: session.booting, applyToken, logout }),
    [session, applyToken, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
