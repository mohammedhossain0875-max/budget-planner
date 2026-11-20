import { createContext, useContext } from 'react'

export interface RegisterData {
  email: string
  password: string
  home_currency: string
  local_currency: string
}

export interface AuthState {
  isLoggedIn: boolean
  login: (email: string, password: string) => Promise<void>
  register: (data: RegisterData) => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth(): AuthState {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used inside <AuthProvider>')
  return auth
}
