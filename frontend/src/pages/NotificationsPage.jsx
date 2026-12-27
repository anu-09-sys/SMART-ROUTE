import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  AlertTriangle,
  Bell,
  Check,
  CheckCheck,
  Clock3,
  PackageCheck,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import api from '../services/api.js'
import { useAuth } from '../context/AuthContext.jsx'

const TYPE_DETAILS = {
  high_risk: { label: 'High risk', icon: ShieldAlert, tone: 'high-risk' },
  delayed_shipment: { label: 'Delayed shipment', icon: AlertTriangle, tone: 'delayed' },
  status_update: { label: 'Status update', icon: PackageCheck, tone: 'status-update' },
  pattern_alert: { label: 'Pattern alert', icon: Sparkles, tone: 'pattern' },
  bottleneck: { label: 'Bottleneck', icon: AlertCircle, tone: 'bottleneck' },
}

function displayDate(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

function MetricCard({ label, value, detail, icon: Icon, tone }) {
  return (
    <article className={`dashboard-kpi ${tone}`}>
      <div className="dashboard-kpi-top">
        <span>{label}</span>
        <span className="dashboard-kpi-icon"><Icon size={18} /></span>
      </div>
      <strong>{value}</strong>
      <span className="dashboard-kpi-detail">{detail}</span>
    </article>
  )
}

export default function NotificationsPage() {
  const { user } = useAuth()
  const isAdmin = user?.role === 'admin'
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [notifications, setNotifications] = useState([])
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [markingAll, setMarkingAll] = useState(false)
  const [activeNotificationId, setActiveNotificationId] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [refreshCount, setRefreshCount] = useState(0)

  useEffect(() => {
    let active = true
    async function loadNotifications() {
      setLoading(true)
      setError('')
      try {
        const [summaryResponse, listResponse] = await Promise.all([
          api.get('/api/notifications/summary'),
          api.get('/api/notifications', {
            params: { unread_only: unreadOnly, limit: 100 },
          }),
        ])
        if (active) {
          setSummary(summaryResponse.data)
          setNotifications(listResponse.data.items)
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }
    loadNotifications()
    return () => {
      active = false
    }
  }, [unreadOnly, refreshCount])

  async function refreshAlerts() {
    setNotice('')
    if (!isAdmin) {
      setRefreshCount((count) => count + 1)
      return
    }
    setRefreshing(true)
    setError('')
    try {
      const response = await api.post('/api/notifications/refresh')
      const count = response.data.generated_count
      setNotice(count
        ? `Generated ${count} new shipment alert${count === 1 ? '' : 's'}.`
        : 'No new shipment alerts were found.')
      if (count > 0) {
        window.dispatchEvent(new Event('smart-route-notifications-updated'))
      }
      setRefreshCount((current) => current + 1)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setRefreshing(false)
    }
  }

  async function markAsRead(notificationId) {
    setActiveNotificationId(notificationId)
    setError('')
    try {
      await api.patch(`/api/notifications/${notificationId}/read`)
      window.dispatchEvent(new Event('smart-route-notifications-updated'))
      setRefreshCount((count) => count + 1)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setActiveNotificationId(null)
    }
  }

  async function markAllAsRead() {
    setMarkingAll(true)
    setError('')
    try {
      await api.post('/api/notifications/read-all')
      setNotice('All notifications marked as read.')
      window.dispatchEvent(new Event('smart-route-notifications-updated'))
      setRefreshCount((count) => count + 1)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setMarkingAll(false)
    }
  }

  return (
    <div className="notifications-page">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow"><Bell size={14} /> Alerts and history</span>
          <h1>Notifications</h1>
          <p>Review shipment risks, delays, and status changes in one place.</p>
        </div>
        <div className="notification-page-actions">
          <button
            className="dashboard-refresh"
            type="button"
            onClick={refreshAlerts}
            disabled={refreshing || loading}
          >
            <RefreshCw size={16} className={refreshing ? 'refresh-spinning' : ''} />
            {refreshing ? 'Checking alerts' : isAdmin ? 'Check alerts' : 'Refresh'}
          </button>
          <button
            className="notification-mark-all"
            type="button"
            onClick={markAllAsRead}
            disabled={markingAll || loading || !summary?.unread_count}
          >
            <CheckCheck size={16} />{markingAll ? 'Updating...' : 'Mark all read'}
          </button>
        </div>
      </header>

      {error && <div className="dashboard-error" role="alert"><AlertCircle size={19} /><div><strong>Notifications could not be updated</strong><p>{error}</p></div></div>}
      {notice && <p className="notification-notice" role="status"><Check size={15} />{notice}</p>}

      <section className="dashboard-kpi-grid" aria-label="Notification summary">
        <MetricCard
          label="Unread"
          value={loading && !summary ? '—' : (summary?.unread_count || 0).toLocaleString()}
          detail="Needs your attention"
          icon={Bell}
          tone="blue"
        />
        <MetricCard
          label="Critical"
          value={loading && !summary ? '—' : (summary?.critical_unread_count || 0).toLocaleString()}
          detail="Unread risk, delay, or bottleneck alerts"
          icon={AlertTriangle}
          tone="orange"
        />
        <MetricCard
          label="Notification History"
          value={loading && !summary ? '—' : (summary?.total_count || 0).toLocaleString()}
          detail="Saved notifications"
          icon={Clock3}
          tone="teal"
        />
      </section>

      <section className="notification-list-panel">
        <header className="notification-list-heading">
          <div>
            <h2>Recent notifications</h2>
            <p>{loading ? 'Updating notification history...' : `${notifications.length} shown · latest 100`}</p>
          </div>
          <label className="notification-unread-filter">
            <input
              type="checkbox"
              checked={unreadOnly}
              onChange={(event) => {
                setNotice('')
                setUnreadOnly(event.target.checked)
              }}
            />
            Unread only
          </label>
        </header>

        {loading ? (
          <div className="notification-empty" role="status"><span className="spinner" /><p>Loading notifications...</p></div>
        ) : notifications.length === 0 ? (
          <div className="notification-empty">
            <span><Bell size={21} /></span>
            <strong>{unreadOnly ? 'No unread notifications' : 'No notifications yet'}</strong>
            <p>{isAdmin
              ? 'Shipment alerts will appear here when overdue or delayed shipments are found.'
              : 'Status change alerts will appear here when shipment records are updated.'}</p>
          </div>
        ) : (
          <ul className="notification-list">
            {notifications.map((item) => {
              const details = TYPE_DETAILS[item.notification_type] || TYPE_DETAILS.status_update
              const Icon = details.icon
              return (
                <li className={`notification-item${item.is_read ? ' read' : ' unread'}${details.tone === 'high-risk' || details.tone === 'delayed' ? ' critical' : ''}`} key={item.notification_id}>
                  <span className={`notification-type-icon ${details.tone}`}><Icon size={18} /></span>
                  <div className="notification-copy">
                    <div className="notification-title-line">
                      <strong>{item.title}</strong>
                      <span className={`notification-type-label ${details.tone}`}>{details.label}</span>
                    </div>
                    <p>{item.message}</p>
                    <div className="notification-meta">
                      <span>{displayDate(item.created_at)}</span>
                      {item.shipment_id && <Link to={`/shipments/${item.shipment_id}`}>View shipment</Link>}
                    </div>
                  </div>
                  {!item.is_read && (
                    <button
                      className="notification-read-button"
                      type="button"
                      aria-label={`Mark as read: ${item.title}`}
                      title="Mark as read"
                      disabled={activeNotificationId === item.notification_id}
                      onClick={() => markAsRead(item.notification_id)}
                    >
                      <Check size={16} />
                    </button>
                  )}
                  {item.is_read && <span className="notification-read-label">Read</span>}
                </li>
              )
            })}
          </ul>
        )}
      </section>

      <p className="notification-data-note">
        Overdue and delayed shipment alerts are generated for active administrators. Shipment status changes are recorded for active users.
      </p>
    </div>
  )
}
