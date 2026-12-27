import { useEffect, useState } from 'react'
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  ClipboardList,
  Info,
  MessageSquareText,
  RefreshCw,
  Send,
  Star,
  Truck,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import api from '../services/api.js'
import { useAuth } from '../context/AuthContext.jsx'

const STAFF_ROLES = ['admin', 'analyst', 'operator']
const COMPLAINT_STATUSES = ['open', 'in_progress', 'resolved', 'closed']

function displayDate(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value))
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

function StatusBadge({ status }) {
  return <span className={`feedback-status status-${status}`}>{status.replace('_', ' ')}</span>
}

export default function CustomerFeedbackPage() {
  const { user } = useAuth()
  const isStaff = STAFF_ROLES.includes(user?.role)
  const [shipmentCode, setShipmentCode] = useState('')
  const [customerName, setCustomerName] = useState('')
  const [rating, setRating] = useState(null)
  const [feedbackText, setFeedbackText] = useState('')
  const [includeComplaint, setIncludeComplaint] = useState(false)
  const [complaintSubject, setComplaintSubject] = useState('')
  const [complaintDescription, setComplaintDescription] = useState('')
  const [complaintPriority, setComplaintPriority] = useState('normal')
  const [submitting, setSubmitting] = useState(false)
  const [lookingUp, setLookingUp] = useState(false)
  const [success, setSuccess] = useState('')
  const [formError, setFormError] = useState('')
  const [lookupError, setLookupError] = useState('')
  const [customerRecords, setCustomerRecords] = useState(null)
  const [staffData, setStaffData] = useState(null)
  const [staffSummary, setStaffSummary] = useState(null)
  const [staffLoading, setStaffLoading] = useState(false)
  const [staffError, setStaffError] = useState('')
  const [refreshCount, setRefreshCount] = useState(0)
  const [updatingComplaintId, setUpdatingComplaintId] = useState(null)

  useEffect(() => {
    if (!isStaff) return undefined
    let active = true
    async function loadStaffData() {
      setStaffLoading(true)
      setStaffError('')
      try {
        const [summaryResponse, feedbackResponse] = await Promise.all([
          api.get('/api/feedback/summary'),
          api.get('/api/feedback'),
        ])
        if (active) {
          setStaffSummary(summaryResponse.data)
          setStaffData(feedbackResponse.data)
        }
      } catch (requestError) {
        if (active) setStaffError(requestError.message)
      } finally {
        if (active) setStaffLoading(false)
      }
    }
    loadStaffData()
    return () => {
      active = false
    }
  }, [isStaff, refreshCount])

  async function lookupCustomerRecords() {
    setLookupError('')
    setCustomerRecords(null)
    if (!shipmentCode.trim() || !customerName.trim()) {
      setLookupError('Enter the shipment ID and the customer name on the shipment.')
      return
    }
    setLookingUp(true)
    try {
      const response = await api.get('/api/feedback/customer', {
        params: {
          shipment_code: shipmentCode.trim(),
          customer_name: customerName.trim(),
        },
      })
      setCustomerRecords(response.data)
    } catch (requestError) {
      setLookupError(requestError.message)
    } finally {
      setLookingUp(false)
    }
  }

  async function submitFeedback(event) {
    event.preventDefault()
    setFormError('')
    setSuccess('')
    if (includeComplaint && (!complaintSubject.trim() || !complaintDescription.trim())) {
      setFormError('Enter a complaint subject and description.')
      return
    }
    setSubmitting(true)
    try {
      const response = await api.post('/api/feedback', {
        shipment_code: shipmentCode.trim(),
        customer_name: customerName.trim(),
        rating,
        feedback_text: feedbackText,
        complaint: includeComplaint
          ? {
            subject: complaintSubject,
            description: complaintDescription,
            priority: complaintPriority,
          }
          : null,
      })
      const result = response.data.result
      setSuccess(result.complaint_id
        ? `Feedback submitted. Complaint #${result.complaint_id} is open.`
        : 'Delivery feedback submitted.')
      setFeedbackText('')
      setRating(null)
      setIncludeComplaint(false)
      setComplaintSubject('')
      setComplaintDescription('')
      setComplaintPriority('normal')
      await lookupCustomerRecords()
      if (isStaff) setRefreshCount((count) => count + 1)
    } catch (requestError) {
      setFormError(requestError.message)
    } finally {
      setSubmitting(false)
    }
  }

  async function updateComplaintStatus(complaintId, status) {
    setUpdatingComplaintId(complaintId)
    setStaffError('')
    try {
      await api.patch(`/api/feedback/complaints/${complaintId}`, { status })
      setRefreshCount((count) => count + 1)
    } catch (requestError) {
      setStaffError(requestError.message)
    } finally {
      setUpdatingComplaintId(null)
    }
  }

  const ratingChartData = [1, 2, 3, 4, 5].map((value) => ({
    rating: `${value} star${value === 1 ? '' : 's'}`,
    count: staffSummary?.rating_counts.find((item) => item.rating === value)?.count || 0,
  }))

  return (
    <div className="feedback-page">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow"><MessageSquareText size={14} /> Customer experience</span>
          <h1>Customer Feedback</h1>
          <p>Share a delivery rating or complaint, then check its progress using the shipment details.</p>
        </div>
        {isStaff && (
          <button
            className="dashboard-refresh"
            type="button"
            onClick={() => setRefreshCount((count) => count + 1)}
            disabled={staffLoading}
          >
            <RefreshCw size={16} className={staffLoading ? 'refresh-spinning' : ''} />
            {staffLoading ? 'Refreshing' : 'Refresh'}
          </button>
        )}
      </header>

      <div className="feedback-customer-layout">
        <section className="feedback-card">
          <header className="feedback-card-heading">
            <span className="feedback-card-icon"><Send size={18} /></span>
            <div>
              <h2>Share your experience</h2>
              <p>Use the shipment ID and customer name recorded on the shipment.</p>
            </div>
          </header>
          <form className="feedback-form" onSubmit={submitFeedback}>
            <div className="feedback-form-grid">
              <label>
                <span>Shipment ID</span>
                <input
                  required
                  maxLength={50}
                  value={shipmentCode}
                  onChange={(event) => setShipmentCode(event.target.value)}
                  placeholder="e.g. SR-100"
                />
              </label>
              <label>
                <span>Customer name on shipment</span>
                <input
                  required
                  maxLength={120}
                  value={customerName}
                  onChange={(event) => setCustomerName(event.target.value)}
                  placeholder="Enter the name used for delivery"
                />
              </label>
            </div>
            <fieldset className="feedback-rating-field">
              <legend>Delivery rating <small>(optional for a complaint)</small></legend>
              <div className="feedback-rating-options">
                {[1, 2, 3, 4, 5].map((value) => (
                  <button
                    className={rating === value ? 'selected' : ''}
                    type="button"
                    key={value}
                    onClick={() => setRating(value)}
                    aria-label={`${value} star${value === 1 ? '' : 's'}`}
                    aria-pressed={rating === value}
                  >
                    <Star size={19} fill={rating != null && value <= rating ? 'currentColor' : 'none'} />
                    <span>{value}</span>
                  </button>
                ))}
                {rating != null && (
                  <button className="feedback-clear-rating" type="button" onClick={() => setRating(null)}>
                    Clear rating
                  </button>
                )}
              </div>
            </fieldset>
            <label>
              <span>Delivery experience</span>
              <textarea
                maxLength={2000}
                rows={3}
                value={feedbackText}
                onChange={(event) => setFeedbackText(event.target.value)}
                placeholder="Tell us what went well or what could be improved."
              />
            </label>
            <label className="feedback-complaint-toggle">
              <input
                type="checkbox"
                checked={includeComplaint}
                onChange={(event) => setIncludeComplaint(event.target.checked)}
              />
              <span>Submit a complaint with this feedback</span>
            </label>
            {includeComplaint && (
              <div className="feedback-complaint-fields">
                <label>
                  <span>Complaint subject</span>
                  <input
                    required
                    maxLength={160}
                    value={complaintSubject}
                    onChange={(event) => setComplaintSubject(event.target.value)}
                    placeholder="Briefly describe the issue"
                  />
                </label>
                <label>
                  <span>Complaint details</span>
                  <textarea
                    required
                    maxLength={4000}
                    rows={3}
                    value={complaintDescription}
                    onChange={(event) => setComplaintDescription(event.target.value)}
                    placeholder="Include the relevant details so the team can investigate."
                  />
                </label>
                <label>
                  <span>Priority</span>
                  <select value={complaintPriority} onChange={(event) => setComplaintPriority(event.target.value)}>
                    <option value="low">Low</option>
                    <option value="normal">Normal</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </label>
              </div>
            )}
            {formError && <p className="feedback-error" role="alert"><AlertCircle size={16} />{formError}</p>}
            {success && <p className="feedback-success" role="status"><CheckCircle2 size={16} />{success}</p>}
            <button className="shipment-primary-button feedback-submit" type="submit" disabled={submitting}>
              <Send size={15} />{submitting ? 'Submitting...' : 'Submit feedback'}
            </button>
          </form>
        </section>

        <section className="feedback-card feedback-lookup-card">
          <header className="feedback-card-heading">
            <span className="feedback-card-icon purple"><ClipboardList size={18} /></span>
            <div>
              <h2>Track feedback and complaints</h2>
              <p>Look up records by shipment ID and the name on the shipment.</p>
            </div>
          </header>
          <button
            className="feedback-secondary-button"
            type="button"
            onClick={lookupCustomerRecords}
            disabled={lookingUp}
          >
            <Truck size={15} />{lookingUp ? 'Checking...' : 'Check shipment records'}
          </button>
          {lookupError && <p className="feedback-error" role="alert"><AlertCircle size={16} />{lookupError}</p>}
          {customerRecords && (
            <div className="feedback-customer-records">
              <section>
                <h3>Your delivery feedback <span>{customerRecords.feedback.length}</span></h3>
                {customerRecords.feedback.length === 0 ? (
                  <p className="feedback-empty">No feedback has been submitted for this shipment.</p>
                ) : customerRecords.feedback.map((item) => (
                  <article className="customer-feedback-item" key={item.feedback_id}>
                    <div className="feedback-stars" aria-label={`${item.rating} out of 5 stars`}>
                      {'★'.repeat(item.rating)}<span>{'★'.repeat(5 - item.rating)}</span>
                    </div>
                    <small>{displayDate(item.submitted_at)}</small>
                    {item.feedback_text && <p>{item.feedback_text}</p>}
                  </article>
                ))}
              </section>
              <section>
                <h3>Complaint status <span>{customerRecords.complaints.length}</span></h3>
                {customerRecords.complaints.length === 0 ? (
                  <p className="feedback-empty">No complaints have been submitted for this shipment.</p>
                ) : customerRecords.complaints.map((item) => (
                  <article className="customer-complaint-item" key={item.complaint_id}>
                    <div>
                      <strong>#{item.complaint_id} · {item.subject}</strong>
                      <StatusBadge status={item.status} />
                    </div>
                    <small>Submitted {displayDate(item.created_at)} · {item.priority} priority</small>
                    <p>{item.description}</p>
                  </article>
                ))}
              </section>
            </div>
          )}
          <p className="feedback-privacy-note"><Info size={14} />Shipment ID and name are matched against the record. This prototype does not link customer identities to login accounts.</p>
        </section>
      </div>

      {isStaff && (
        <section className="feedback-staff-section">
          <header className="feedback-staff-heading">
            <div>
              <span className="dashboard-eyebrow"><BarChart3 size={14} /> Internal overview</span>
              <h2>Feedback and complaint analytics</h2>
              <p>Use recent ratings and complaint statuses to follow customer experience trends.</p>
            </div>
          </header>
          {staffError && <p className="feedback-error" role="alert"><AlertCircle size={16} />{staffError}</p>}
          <div className="dashboard-kpi-grid">
            <MetricCard
              label="Customer Ratings"
              value={staffLoading && !staffSummary ? '—' : (staffSummary?.feedback_count || 0).toLocaleString()}
              detail="Saved delivery reviews"
              icon={MessageSquareText}
              tone="blue"
            />
            <MetricCard
              label="Average Rating"
              value={staffSummary?.average_rating == null ? '—' : `${Number(staffSummary.average_rating).toFixed(1)} / 5`}
              detail="Across recorded reviews"
              icon={Star}
              tone="green"
            />
            <MetricCard
              label="Complaints"
              value={staffLoading && !staffSummary ? '—' : (staffSummary?.complaint_count || 0).toLocaleString()}
              detail="All recorded complaints"
              icon={ClipboardList}
              tone="orange"
            />
            <MetricCard
              label="Open / In Progress"
              value={staffLoading && !staffSummary ? '—' : (staffSummary?.active_complaint_count || 0).toLocaleString()}
              detail="Need follow-up"
              icon={AlertCircle}
              tone="teal"
            />
          </div>
          <div className="dashboard-chart-grid feedback-analytics-grid">
            <section className="dashboard-panel">
              <header className="dashboard-panel-heading">
                <div><h2>Rating Distribution</h2><p>Number of submitted ratings by score</p></div>
                <Star size={17} aria-hidden="true" />
              </header>
              {staffLoading ? (
                <div className="dashboard-chart-loading" role="status"><span className="spinner" /><span>Loading feedback...</span></div>
              ) : staffSummary?.feedback_count ? (
                <div className="dashboard-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={ratingChartData}>
                      <CartesianGrid stroke="#edf1f7" vertical={false} />
                      <XAxis dataKey="rating" tickLine={false} axisLine={false} />
                      <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
                      <Tooltip />
                      <Bar dataKey="count" name="Ratings" fill="#f3ad45" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="dashboard-chart-empty">
                  <span><Star size={20} /></span><strong>No ratings yet</strong>
                  <p>Rating analytics will appear when customers share feedback.</p>
                </div>
              )}
            </section>
            <section className="dashboard-panel feedback-status-summary">
              <header className="dashboard-panel-heading">
                <div><h2>Complaint Status</h2><p>Current follow-up workload</p></div>
                <ClipboardList size={17} aria-hidden="true" />
              </header>
              {staffLoading ? (
                <div className="dashboard-chart-loading" role="status"><span className="spinner" /><span>Loading complaints...</span></div>
              ) : !staffSummary?.complaint_count ? (
                <div className="dashboard-chart-empty">
                  <span><ClipboardList size={20} /></span><strong>No complaints yet</strong>
                  <p>Submitted complaints and their status will appear here.</p>
                </div>
              ) : (
                <div className="feedback-status-counts">
                  {COMPLAINT_STATUSES.map((status) => {
                    const count = staffSummary.complaint_status_counts
                      .find((item) => item.status === status)?.count || 0
                    return <div key={status}><StatusBadge status={status} /><strong>{count}</strong></div>
                  })}
                </div>
              )}
            </section>
          </div>
          <section className="feedback-staff-panel">
            <header className="analytics-table-heading">
              <div><h2>Customer Reviews</h2><p>Latest 200 submitted reviews</p></div>
              <span>{staffData?.feedback.length || 0} records</span>
            </header>
            <div className="analytics-table-scroll">
              <table className="analytics-table">
                <thead><tr><th>Submitted</th><th>Shipment</th><th>Customer</th><th>Route</th><th>Rating</th><th>Experience</th></tr></thead>
                <tbody>
                  {staffLoading ? (
                    <tr><td className="analytics-empty-cell" colSpan={6}>Loading reviews...</td></tr>
                  ) : !staffData?.feedback.length ? (
                    <tr><td className="analytics-empty-cell" colSpan={6}>No customer reviews have been submitted.</td></tr>
                  ) : staffData.feedback.map((item) => (
                    <tr key={item.feedback_id}>
                      <td>{displayDate(item.submitted_at)}</td>
                      <td>{item.shipment_code}</td>
                      <td>{item.customer_name}</td>
                      <td>{item.origin} → {item.destination}</td>
                      <td><span className="feedback-table-rating">★ {item.rating}/5</span></td>
                      <td className="feedback-table-text">{item.feedback_text || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="feedback-staff-panel">
            <header className="analytics-table-heading">
              <div><h2>Complaint Management</h2><p>Update status as each complaint is investigated.</p></div>
              <span>{staffData?.complaints.length || 0} records</span>
            </header>
            <div className="analytics-table-scroll">
              <table className="analytics-table">
                <thead><tr><th>Created</th><th>Complaint</th><th>Shipment</th><th>Customer</th><th>Priority</th><th>Status</th></tr></thead>
                <tbody>
                  {staffLoading ? (
                    <tr><td className="analytics-empty-cell" colSpan={6}>Loading complaints...</td></tr>
                  ) : !staffData?.complaints.length ? (
                    <tr><td className="analytics-empty-cell" colSpan={6}>No complaints have been submitted.</td></tr>
                  ) : staffData.complaints.map((item) => (
                    <tr key={item.complaint_id}>
                      <td>{displayDate(item.created_at)}</td>
                      <td className="feedback-complaint-table-text"><strong>#{item.complaint_id} · {item.subject}</strong><span>{item.description}</span></td>
                      <td>{item.shipment_code || 'Shipment removed'}</td>
                      <td>{item.customer_name}</td>
                      <td><span className={`feedback-priority priority-${item.priority}`}>{item.priority}</span></td>
                      <td>
                        {['admin', 'operator'].includes(user?.role) ? (
                          <select
                            className="feedback-status-select"
                            aria-label={`Status for complaint ${item.complaint_id}`}
                            value={item.status}
                            disabled={updatingComplaintId === item.complaint_id}
                            onChange={(event) => updateComplaintStatus(item.complaint_id, event.target.value)}
                          >
                            {COMPLAINT_STATUSES.map((status) => (
                              <option key={status} value={status}>{status.replace('_', ' ')}</option>
                            ))}
                          </select>
                        ) : <StatusBadge status={item.status} />}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </section>
      )}
    </div>
  )
}
