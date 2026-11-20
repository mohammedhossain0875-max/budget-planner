import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, getToken, setToken, setUnauthorizedHandler } from '../api/client'
import type { User } from '../api/types'
import { AuthContext, type AuthState, type RegisterData } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [token, setTokenState] = useState<string | null>(getToken)

  const logout = useCallback(() => {
    setToken(null)
    setTokenState(null)
    // Forget all cached data, so the next person to log in never sees it.
    queryClient.clear()
  }, [queryClient])

  // If any request comes back 401 (token expired), log out automatically.
  useEffect(() => setUnauthorizedHandler(logout), [logout])

  const login = useCallback(async (email: string, password: string) => {
    // The backend uses the standard OAuth2 form format: the email goes in "username".
    const body = new URLSearchParams({ username: email, password })
    const result = await api<{ access_token: string }>('/auth/login', { method: 'POST', body })
    queryClient.clear()
    setToken(result.access_token)
    setTokenState(result.access_token)
  }, [queryClient])

  const register = useCallback(async (data: RegisterData) => {
    await api<User>('/auth/register', { method: 'POST', body: JSON.stringify(data) })
    await login(data.email, data.password)
  }, [login])

  const value = useMemo<AuthState>(
    () => ({ isLoggedIn: token !== null, login, register, logout }),
    [token, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
