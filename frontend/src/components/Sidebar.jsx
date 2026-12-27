import { useState } from 'react'
import { LayoutDashboard, PackageSearch, Bell, BarChart3, LogOut, Settings, Route, Sparkles, MessageSquareText, Lightbulb, Database } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'

const navigation = [
  { label: 'Overview', to: '/', icon: LayoutDashboard },
  { label: 'Shipments', to: '/shipments', icon: PackageSearch },
  { label: 'Route Analysis', to: '/routes', icon: Route },
  { label: 'Analytics', to: '/analytics', icon: BarChart3 },
  { label: 'Predictions', to: '/predictions', icon: Sparkles },
  { label: 'Customer Feedback', to: '/feedback', icon: MessageSquareText },
  { label: 'Notifications', to: '/notifications', icon: Bell },
  { label: 'Business Insights', to: '/insights', icon: Lightbulb },
  { label: 'Data Management', to: '/datasets', icon: Database },
]

export default function Sidebar({ open }) {
  const { user, logout } = useAuth()
  const [logoutError, setLogoutError] = useState('')

  async function handleLogout() {
    setLogoutError('')
    try {
      await logout()
    } catch (error) {
      setLogoutError(error.message)
    }
  }

  return (
    <aside className={`sidebar${open ? ' open' : ''}`}>
      <NavLink className="brand" to="/">
        <span className="brand-mark"><Route size={21} /></span>
        <span>
          <span className="brand-name">SmartRoute</span>
          <span className="brand-subtitle">Logistics intelligence</span>
        </span>
      </NavLink>

      <span className="nav-section-label">Workspace</span>
      <nav className="sidebar-nav" aria-label="Primary navigation">
        {navigation.map(({ label, to, icon: Icon }) => (
          <NavLink
            key={to}
            className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
            to={to}
          >
            <Icon size={18} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-user">
        <span className="avatar">{user?.name?.slice(0, 1).toUpperCase() || 'U'}</span>
        <div>
          <div className="user-name">{user?.name || 'SmartRoute user'}</div>
          <div className="user-role">{user?.role || 'User'}</div>
        </div>
        <Settings size={16} style={{ marginLeft: 'auto', color: '#64748b' }} aria-hidden="true" />
        <button
          className="sidebar-logout"
          type="button"
          onClick={handleLogout}
          aria-label="Sign out"
          title="Sign out"
        >
          <LogOut size={16} />
        </button>
      </div>
      {logoutError && <p className="sidebar-error" role="alert">{logoutError}</p>}
    </aside>
  )
}
