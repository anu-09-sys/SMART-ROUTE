import { useEffect, useState } from 'react'
import { Bell, Menu } from 'lucide-react'
import { useLocation, useNavigate } from 'react-router-dom'
import api from '../services/api.js'

export default function Topbar({ onMenu }) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [unreadCount, setUnreadCount] = useState(0)
  const [notificationError, setNotificationError] = useState('')

  useEffect(() => {
    let active = true
    async function loadUnreadCount() {
      try {
        const response = await api.get('/api/notifications/summary')
        if (active) {
          setUnreadCount(response.data.unread_count)
          setNotificationError('')
        }
      } catch (error) {
        if (active) setNotificationError(error.message)
      }
    }
    const handleNotificationUpdate = () => loadUnreadCount()
    loadUnreadCount()
    window.addEventListener('smart-route-notifications-updated', handleNotificationUpdate)
    return () => {
      active = false
      window.removeEventListener('smart-route-notifications-updated', handleNotificationUpdate)
    }
  }, [pathname])

  return (
    <header className="topbar">
      <button className="menu-button" type="button" onClick={onMenu} aria-label="Open navigation">
        <Menu size={20} />
      </button>
      <div className="topbar-title">SmartRoute Workspace</div>
      <div className="topbar-actions">
        <button
          className="icon-button topbar-notifications"
          type="button"
          aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ''}`}
          title={notificationError ? `Notification count unavailable: ${notificationError}` : undefined}
          onClick={() => navigate('/notifications')}
        >
          <Bell size={18} />
          {unreadCount > 0 && (
            <span className="notification-badge">{unreadCount > 99 ? '99+' : unreadCount}</span>
          )}
        </button>
        {notificationError && <span className="sr-only" role="status">Notification count unavailable: {notificationError}</span>}
      </div>
    </header>
  )
}
