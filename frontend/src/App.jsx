import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import './App.css'
import { AuthProvider } from './context/AuthContext.jsx'
import AppLayout from './layouts/AppLayout.jsx'
const DashboardPage = lazy(() => import('./pages/DashboardPage.jsx'))
const AnalyticsPage = lazy(() => import('./pages/AnalyticsPage.jsx'))
const PredictionPage = lazy(() => import('./pages/PredictionPage.jsx'))
const RoutesPage = lazy(() => import('./pages/RoutesPage.jsx'))
const CustomerFeedbackPage = lazy(() => import('./pages/CustomerFeedbackPage.jsx'))
const NotificationsPage = lazy(() => import('./pages/NotificationsPage.jsx'))
const BusinessIntelligencePage = lazy(() => import('./pages/BusinessIntelligencePage.jsx'))
const DatasetManagementPage = lazy(() => import('./pages/DatasetManagementPage.jsx'))
import ShipmentDetailsPage from './pages/ShipmentDetailsPage.jsx'
import ShipmentFormPage from './pages/ShipmentFormPage.jsx'
import ShipmentsPage from './pages/ShipmentsPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'
import { GuestRoute, ProtectedRoute } from './components/AuthRoutes.jsx'
import NotFound from './pages/NotFound.jsx'

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route
            path="/login"
            element={<GuestRoute><LoginPage /></GuestRoute>}
          />
          <Route
            path="/register"
            element={<GuestRoute><RegisterPage /></GuestRoute>}
          />
          <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
            <Route
              path="/"
              element={(
                <Suspense fallback={<div className="dashboard-route-loading" role="status"><span className="spinner" /></div>}>
                  <DashboardPage />
                </Suspense>
              )}
            />
            <Route path="setup" element={<Navigate to="/" replace />} />
            <Route path="shipments" element={<ShipmentsPage />} />
            <Route path="shipments/new" element={<ShipmentFormPage />} />
            <Route path="shipments/:shipmentId/edit" element={<ShipmentFormPage />} />
            <Route path="shipments/:shipmentId" element={<ShipmentDetailsPage />} />
            <Route
              path="routes"
              element={(
                <Suspense fallback={<div className="dashboard-route-loading" role="status"><span className="spinner" /></div>}>
                  <RoutesPage />
                </Suspense>
              )}
            />
            <Route
              path="analytics"
              element={(
                <Suspense fallback={<div className="dashboard-route-loading" role="status"><span className="spinner" /></div>}>
                  <AnalyticsPage />
                </Suspense>
              )}
            />
            <Route
              path="predictions"
              element={(
                <Suspense fallback={<div className="dashboard-route-loading" role="status"><span className="spinner" /></div>}>
                  <PredictionPage />
                </Suspense>
              )}
            />
            <Route
              path="feedback"
              element={(
                <Suspense fallback={<div className="dashboard-route-loading" role="status"><span className="spinner" /></div>}>
                  <CustomerFeedbackPage />
                </Suspense>
              )}
            />
            <Route
              path="notifications"
              element={(
                <Suspense fallback={<div className="dashboard-route-loading" role="status"><span className="spinner" /></div>}>
                  <NotificationsPage />
                </Suspense>
              )}
            />
            <Route
              path="insights"
              element={(
                <Suspense fallback={<div className="dashboard-route-loading" role="status"><span className="spinner" /></div>}>
                  <BusinessIntelligencePage />
                </Suspense>
              )}
            />
            <Route
              path="datasets"
              element={(
                <Suspense fallback={<div className="dashboard-route-loading" role="status"><span className="spinner" /></div>}>
                  <DatasetManagementPage />
                </Suspense>
              )}
            />
          </Route>
          <Route path="*" element={<NotFound />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}

export default App
