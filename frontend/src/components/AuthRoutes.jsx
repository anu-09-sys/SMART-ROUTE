import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'
import ErrorState from './ErrorState.jsx'
import LoadingState from './LoadingState.jsx'

export function ProtectedRoute({ children }) {
  const { user, loading, authError, refreshUser } = useAuth()
  const location = useLocation()

  if (loading) {
    return <LoadingState label="Checking your session..." />
  }
  if (authError) {
    return <ErrorState message={authError.message} onRetry={refreshUser} />
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location }} />
  }
  return children
}

export function GuestRoute({ children }) {
  const { user, loading, authError } = useAuth()

  if (loading && !authError) {
    return <LoadingState label="Checking your session..." />
  }
  if (user) {
    return <Navigate to="/" replace />
  }
  return children
}
