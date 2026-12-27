import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  Database,
  Download,
  FileSpreadsheet,
  FileUp,
  PackageCheck,
  RefreshCw,
  ShieldCheck,
  Star,
  Truck,
  Warehouse,
} from 'lucide-react'
import api from '../services/api.js'

function number(value) {
  return Number(value || 0).toLocaleString()
}

function summaryNumber(summary, field, loading) {
  if (loading) return '…'
  return summary ? number(summary[field]) : '—'
}

function rating(value) {
  return value == null ? '—' : `${Number(value).toFixed(1)} / 5`
}

async function errorMessage(error) {
  const responseBody = error.response?.data
  if (responseBody instanceof Blob) {
    try {
      const payload = JSON.parse(await responseBody.text())
      if (typeof payload.error === 'string') return payload.error
      if (payload.error?.message) return payload.error.message
    } catch {
      return error.message
    }
  }
  return error.message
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

function DatasetAction({ icon: Icon, title, description, buttonLabel, onClick, disabled, busy }) {
  return (
    <article className="dataset-action-card">
      <span className="dataset-action-icon"><Icon size={19} /></span>
      <div className="dataset-action-copy">
        <h2>{title}</h2>
        <p>{description}</p>
      </div>
      <button
        className="shipment-secondary-button"
        type="button"
        onClick={onClick}
        disabled={disabled || busy}
      >
        {busy ? <RefreshCw size={15} className="refresh-spinning" /> : <Download size={15} />}
        {busy ? 'Preparing...' : buttonLabel}
      </button>
    </article>
  )
}

export default function DatasetManagementPage() {
  const fileInput = useRef(null)
  const [summary, setSummary] = useState(null)
  const [file, setFile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshCount, setRefreshCount] = useState(0)
  const [busyAction, setBusyAction] = useState('')
  const [error, setError] = useState('')
  const [uploadError, setUploadError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    async function loadSummary() {
      setLoading(true)
      setError('')
      try {
        const response = await api.get('/api/datasets/summary')
        if (active) setSummary(response.data)
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadSummary()
    return () => {
      active = false
    }
  }, [refreshCount])

  async function downloadDataset(endpoint, filename, action, successMessage) {
    setBusyAction(action)
    setError('')
    setNotice('')
    try {
      const response = await api.get(endpoint, { responseType: 'blob' })
      const objectUrl = URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
      setNotice(successMessage)
    } catch (requestError) {
      setError(await errorMessage(requestError))
    } finally {
      setBusyAction('')
    }
  }

  async function importDataset(event) {
    event.preventDefault()
    if (!file) {
      setUploadError('Choose a CSV or .xlsx file first.')
      return
    }
    setBusyAction('import')
    setError('')
    setUploadError('')
    setNotice('')
    try {
      const body = new FormData()
      body.append('file', file)
      const response = await api.post('/api/shipments/import', body, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
      })
      setNotice(`${number(response.data.imported_count)} shipment records imported successfully.`)
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      setRefreshCount((countValue) => countValue + 1)
    } catch (requestError) {
      setUploadError(requestError.message)
    } finally {
      setBusyAction('')
    }
  }

  return (
    <div className="datasets-page">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow"><Database size={14} /> Stage 15 · Dataset management</span>
          <h1>Dataset Management</h1>
          <p>Review live shipment data, create a 1,000-row sample, and safely import or export CSV datasets.</p>
        </div>
        <button
          className="dashboard-refresh"
          type="button"
          onClick={() => setRefreshCount((countValue) => countValue + 1)}
          disabled={loading}
        >
          <RefreshCw size={16} className={loading ? 'refresh-spinning' : ''} />
          {loading ? 'Refreshing' : 'Refresh'}
        </button>
      </header>

      {notice && <div className="shipment-notice" role="status">{notice}</div>}
      {error && (
        <div className="dashboard-error" role="alert">
          <AlertTriangle size={20} />
          <div><strong>Dataset information could not be loaded</strong><p>{error}</p></div>
          <button type="button" onClick={() => setRefreshCount((countValue) => countValue + 1)}>Retry</button>
        </div>
      )}

      <section className="dashboard-kpi-grid dataset-kpi-grid" aria-label="Current dataset summary">
        <MetricCard
          label="Shipment records"
          value={summaryNumber(summary, 'total_shipments', loading)}
          detail="Stored in the SmartRoute database"
          icon={Database}
          tone="blue"
        />
        <MetricCard
          label="Successfully delivered"
          value={summaryNumber(summary, 'delivered_shipments', loading)}
          detail="Delivered status records"
          icon={PackageCheck}
          tone="green"
        />
        <MetricCard
          label="Delayed"
          value={summaryNumber(summary, 'delayed_shipments', loading)}
          detail="Currently marked delayed"
          icon={Truck}
          tone="orange"
        />
        <MetricCard
          label="Customer ratings"
          value={summaryNumber(summary, 'rated_shipments', loading)}
          detail={`Average rating: ${summary ? rating(summary.average_customer_rating) : '—'}`}
          icon={Star}
          tone="purple"
        />
      </section>

      <section className="dataset-actions" aria-label="Dataset downloads">
        <DatasetAction
          icon={FileSpreadsheet}
          title="Generate sample dataset"
          description="Download exactly 1,000 synthetic shipment rows with a mix of delivered, delayed, in-transit, and pending records. Ratings are included for some completed shipments."
          buttonLabel="Download sample CSV"
          busy={busyAction === 'sample'}
          onClick={() => downloadDataset(
            '/api/datasets/sample.csv',
            'smartroute-sample-1000.csv',
            'sample',
            'The 1,000-row sample CSV is ready. Downloading did not change database records.',
          )}
        />
        <DatasetAction
          icon={Download}
          title="Export current database"
          description="Export the shipment records currently stored in MySQL, including their latest customer rating when available."
          buttonLabel="Export shipments CSV"
          busy={busyAction === 'export'}
          disabled={loading || !summary?.total_shipments}
          onClick={() => downloadDataset(
            '/api/datasets/export.csv',
            'smartroute-shipments.csv',
            'export',
            'The current shipment export is ready.',
          )}
        />
      </section>

      <section className="dataset-import-panel">
        <div className="dataset-import-heading">
          <span className="dataset-action-icon"><FileUp size={19} /></span>
          <div>
            <h2>Import a shipment dataset</h2>
            <p>CSV and Excel (.xlsx) files are validated before any records are saved.</p>
          </div>
        </div>
        <form className="dataset-upload-form" onSubmit={importDataset}>
          <input
            ref={fileInput}
            type="file"
            accept=".csv,.xlsx"
            aria-label="Dataset CSV or Excel file"
            onChange={(event) => {
              setFile(event.target.files?.[0] || null)
              setUploadError('')
            }}
          />
          <button className="shipment-primary-button" type="submit" disabled={!file || busyAction === 'import'}>
            <FileUp size={16} />
            {busyAction === 'import' ? 'Validating and importing...' : 'Validate and import'}
          </button>
        </form>
        {file && <p className="dataset-selected-file">{file.name}</p>}
        {uploadError && <p className="shipment-inline-error" role="alert">{uploadError}</p>}
        <p className="dataset-import-note">
          <ShieldCheck size={15} />
          The import is atomic: invalid rows or duplicate Shipment IDs reject the whole file. Up to 5,000 rows are accepted per import. A Customer Rating column is optional and is saved as shipment feedback.
        </p>
      </section>

      <section className="dataset-quality-panel">
        <header className="bi-table-heading">
          <div>
            <h2>Data quality and coverage</h2>
            <p>Counts are computed from current database records; unassigned references are allowed by the shipment schema.</p>
          </div>
          <Warehouse size={18} aria-hidden="true" />
        </header>
        <div className="dataset-quality-grid">
          <div><span>In transit</span><strong>{summaryNumber(summary, 'in_transit_shipments', loading)}</strong></div>
          <div><span>Pending</span><strong>{summaryNumber(summary, 'pending_shipments', loading)}</strong></div>
          <div><span>Cancelled</span><strong>{summaryNumber(summary, 'cancelled_shipments', loading)}</strong></div>
          <div><span>Without driver</span><strong>{summaryNumber(summary, 'shipments_without_driver', loading)}</strong></div>
          <div><span>Without warehouse</span><strong>{summaryNumber(summary, 'shipments_without_warehouse', loading)}</strong></div>
          <div><span>Delivered without actual date</span><strong>{summaryNumber(summary, 'delivered_without_actual_date', loading)}</strong></div>
        </div>
      </section>
    </div>
  )
}
