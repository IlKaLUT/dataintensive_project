const TOKEN_KEY = 'medscripts.token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(`Request failed with status ${status}`)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export async function api(path, { method = 'GET', body, auth = false } = {}) {
  const headers = { 'Cache-Control': 'no-cache' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let res
  try {
    res = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check that the backend is running.')
  }

  let data
  const probe = res.clone()
  try {
    data = await res.json()
  } catch {
    if (res.ok) {
      const contentType = probe.headers.get('content-type') ?? 'unknown'
      let snippet
      try {
        snippet = (await probe.text()).slice(0, 120)
      } catch {
        snippet = '<unreadable body>'
      }
      throw new ApiError(
        res.status,
        `Non-JSON response (status ${res.status}, content-type ${contentType}) from ${path}. Body starts with: ${snippet}`,
      )
    }
    data = null
  }

  if (!res.ok) {
    if (res.status === 401 && auth) {
      window.dispatchEvent(new Event('auth:expired'))
    }
    throw new ApiError(res.status, data?.detail ?? data?.error ?? res.statusText)
  }
  return data
}

export function formatApiError(err) {
  if (err instanceof ApiError) {
    const d = err.detail
    if (typeof d === 'string' && d) return d
    if (Array.isArray(d)) {
      return d
        .map((e) => `${(e.loc ?? []).slice(1).join('.') || 'input'}: ${e.msg}`)
        .join('; ')
    }
    if (d && typeof d === 'object') return Object.values(d).join('; ')
    return err.message
  }
  if (err instanceof Error) return err.message
  return String(err ?? 'Something went wrong')
}
