// A small wrapper around fetch: adds the login token, turns errors into
// readable messages, and logs the user out if the token has expired.

const API_URL = import.meta.env.VITE_API_URL ?? '/api'
const TOKEN_KEY = 'budget-planner-token'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// Decision 19: the token is kept in localStorage so you stay logged in after a refresh.
// Wrapped in try/catch because storage can be blocked (e.g. some private windows).
export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    // Storage unavailable: the login still works until the page is refreshed.
  }
}

// The auth context registers what to do when the backend says "not logged in".
let onUnauthorized: () => void = () => {}
export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler
}

// FastAPI errors look like {"detail": "message"} or, for validation errors,
// {"detail": [{"loc": ["body", "amount"], "msg": "..."}]}.
function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => {
        const field = d.loc?.at(-1)
        const msg = (d.msg ?? 'Invalid value').replace(/^Value error, /, '')
        return field && typeof field === 'string' ? `${field.replace(/_/g, ' ')}: ${msg}` : msg
      })
      .join(' · ')
  }
  if (status === 503) return 'Exchange rates are unavailable right now. Try again shortly.'
  return `Something went wrong (error ${status})`
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.body && typeof init.body === 'string') headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers })
  } catch {
    throw new ApiError(0, "Can't reach the server. Is the backend running?")
  }

  if (response.status === 401 && token) {
    onUnauthorized() // token expired or invalid
  }
  if (response.status === 204) return undefined as T

  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) throw new ApiError(response.status, errorMessage(body, response.status))
  return body as T
}

/** Builds "?month=2026-11&category=rent", skipping empty values. */
export function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}
