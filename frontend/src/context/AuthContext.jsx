import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import api from '../services/api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState(null)

  const refreshUser = useCallback(async () => {
    setLoading(true)
    setAuthError(null)
    try {
      const response = await api.get('/api/auth/me', {
        validateStatus: (status) => status === 200 || status === 401,
      })
      setUser(response.status === 200 ? response.data.user : null)
    } catch (error) {
      setAuthError(error)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshUser()
  }, [refreshUser])

  const login = useCallback(async (credentials) => {
    const response = await api.post('/api/auth/login', credentials)
    setAuthError(null)
    setUser(response.data.user)
    return response.data.user
  }, [])

  const register = useCallback(async (details) => {
    const response = await api.post('/api/auth/register', details)
    setAuthError(null)
    setUser(response.data.user)
    return response.data.user
  }, [])

  const logout = useCallback(async () => {
    await api.post('/api/auth/logout')
    setUser(null)
  }, [])

  const value = useMemo(() => ({
    user,
    loading,
    authError,
    isAuthenticated: Boolean(user),
    login,
    register,
    logout,
    refreshUser,
  }), [user, loading, authError, login, register, logout, refreshUser])

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return context
}
