import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  ArrowDownWideNarrow,
  ArrowUpDown,
  FileSpreadsheet,
  FileUp,
  PackagePlus,
  Pencil,
  Search,
  Trash2,
  Truck,
} from 'lucide-react'
import api from '../services/api.js'

const pageSize = 10
const statusLabels = {
  pending: 'Pending',
  in_transit: 'In transit',
  delivered: 'Delivered',
  delayed: 'Delayed',
  cancelled: 'Cancelled',
}

const importTemplate = [
  'Shipment ID',
  'Customer Name',
  'Order Date',
  'Dispatch Date',
  'Expected Delivery Date',
  'Actual Delivery Date',
  'Origin',
  'Destination',
  'Distance',
  'Driver ID',
  'Warehouse ID',
  'Traffic Condition',
  'Weather Condition',
  'Warehouse Processing Time',
  'Transportation Cost',
  'Delivery Status',
].join(',')

function displayDate(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(`${value}T00:00:00`))
}

function SortButton({ label, field, sortBy, sortOrder, onSort }) {
  const active = sortBy === field
  const Icon = active ? ArrowDownWideNarrow : ArrowUpDown
  return (
    <button className="shipment-sort-button" type="button" onClick={() => onSort(field)}>
      {label}<Icon size={13} className={active && sortOrder === 'asc' ? 'sort-ascending' : ''} />
    </button>
  )
}

export default function ShipmentsPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const fileInput = useRef(null)
  const [filters, setFilters] = useState({
    search: '',
    status: '',
    origin: '',
    destination: '',
    start_date: '',
    end_date: '',
  })
  const [appliedFilters, setAppliedFilters] = useState({})
  const [sortBy, setSortBy] = useState('order_date')
  const [sortOrder, setSortOrder] = useState('desc')
  const [page, setPage] = useState(1)
  const [listData, setListData] = useState({ items: [], pagination: null })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState(location.state?.notice || '')
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')

  useEffect(() => {
    let active = true
    const params = {
      ...appliedFilters,
      page,
      page_size: pageSize,
      sort_by: sortBy,
      sort_order: sortOrder,
    }

    async function loadShipments() {
      setLoading(true)
      setError('')
      try {
        const response = await api.get('/api/shipments', { params })
        if (active) setListData(response.data)
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadShipments()
    return () => {
      active = false
    }
  }, [appliedFilters, page, sortBy, sortOrder])

  function updateFilter(event) {
    setFilters((current) => ({ ...current, [event.target.name]: event.target.value }))
  }

  function applyFilters(event) {
    event.preventDefault()
    if (filters.start_date && filters.end_date && filters.start_date > filters.end_date) {
      setError('Start date must be on or before end date.')
      return
    }
    setError('')
    setPage(1)
    setAppliedFilters(Object.fromEntries(
      Object.entries(filters).filter(([, value]) => value),
    ))
  }

  function sortShipments(field) {
    setSortOrder(sortBy === field && sortOrder === 'asc' ? 'desc' : 'asc')
    setSortBy(field)
    setPage(1)
  }

  async function deleteShipment(shipment) {
    if (!window.confirm(`Delete shipment ${shipment.shipment_code}? This cannot be undone.`)) {
      return
    }
    setError('')
    setNotice('')
    try {
      await api.delete(`/api/shipments/${shipment.shipment_id}`)
      setNotice(`Shipment ${shipment.shipment_code} was deleted.`)
      setPage(1)
      setAppliedFilters((current) => ({ ...current }))
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  async function uploadShipments(event) {
    event.preventDefault()
    if (!file) {
      setUploadError('Choose a CSV or .xlsx file first.')
      return
    }
    setUploading(true)
    setUploadError('')
    setNotice('')
    try {
      const body = new FormData()
      body.append('file', file)
      const response = await api.post('/api/shipments/import', body, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
      })
      setNotice(`${response.data.imported_count} shipment(s) imported successfully.`)
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      setPage(1)
      setAppliedFilters((current) => ({ ...current }))
    } catch (requestError) {
      setUploadError(requestError.message)
    } finally {
      setUploading(false)
    }
  }

  const pagination = listData.pagination
  const templateUrl = `data:text/csv;charset=utf-8,${encodeURIComponent(importTemplate)}`

  return (
    <div className="shipments-page">
      <header className="shipment-page-header">
        <div>
          <span className="dashboard-eyebrow"><Truck size={14} /> Operations</span>
          <h1>Shipment Management</h1>
          <p>Search, review, and manage delivery records across your network.</p>
        </div>
        <Link className="shipment-primary-button" to="/shipments/new">
          <PackagePlus size={17} /> Add shipment
        </Link>
      </header>

      {notice && <div className="shipment-notice" role="status">{notice}</div>}

      <section className="shipment-import-panel" aria-label="Bulk shipment import">
        <div className="shipment-import-copy">
          <span className="shipment-import-icon"><FileSpreadsheet size={19} /></span>
          <div>
            <h2>Bulk import</h2>
            <p>Upload CSV or Excel (.xlsx). Imports are validated and saved as one transaction.</p>
          </div>
        </div>
        <form className="shipment-upload-form" onSubmit={uploadShipments}>
          <input
            ref={fileInput}
            type="file"
            accept=".csv,.xlsx"
            aria-label="Shipment CSV or Excel file"
            onChange={(event) => {
              setFile(event.target.files?.[0] || null)
              setUploadError('')
            }}
          />
          <a href={templateUrl} download="smartroute-shipment-template.csv">
            Download template
          </a>
          <button type="submit" disabled={!file || uploading}>
            <FileUp size={16} /> {uploading ? 'Importing...' : 'Import file'}
          </button>
        </form>
        {uploadError && <p className="shipment-inline-error" role="alert">{uploadError}</p>}
      </section>

      <form className="shipment-filter-panel" onSubmit={applyFilters}>
        <label className="shipment-search-field">
          <span>Shipment ID</span>
          <span className="shipment-search-input">
            <Search size={16} />
            <input
              name="search"
              type="search"
              value={filters.search}
              onChange={updateFilter}
              placeholder="Search shipment ID"
              maxLength={50}
            />
          </span>
        </label>
        <label>
          <span>Status</span>
          <select name="status" value={filters.status} onChange={updateFilter}>
            <option value="">All statuses</option>
            {Object.entries(statusLabels).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>
        <label>
          <span>Origin</span>
          <input name="origin" value={filters.origin} onChange={updateFilter} maxLength={100} placeholder="Any origin" />
        </label>
        <label>
          <span>Destination</span>
          <input name="destination" value={filters.destination} onChange={updateFilter} maxLength={100} placeholder="Any destination" />
        </label>
        <label>
          <span>From order date</span>
          <input
            name="start_date"
            type="date"
            value={filters.start_date}
            max={filters.end_date || undefined}
            onChange={updateFilter}
          />
        </label>
        <label>
          <span>To order date</span>
          <input
            name="end_date"
            type="date"
            value={filters.end_date}
            min={filters.start_date || undefined}
            onChange={updateFilter}
          />
        </label>
        <button className="shipment-filter-button" type="submit">Apply filters</button>
      </form>

      {error ? (
        <div className="shipment-error" role="alert">
          <strong>Shipment records could not be loaded.</strong>
          <span>{error}</span>
          <button type="button" onClick={() => setAppliedFilters((current) => ({ ...current }))}>Retry</button>
        </div>
      ) : (
        <section className="shipment-table-panel">
          <div className="shipment-table-heading">
            <div>
              <h2>Shipment records</h2>
              <p>{pagination ? `${pagination.total.toLocaleString()} total records` : 'Loading records...'}</p>
            </div>
            <span className="shipment-table-refresh">{loading ? 'Updating...' : 'Database connected'}</span>
          </div>

          <div className="shipment-table-scroll">
            <table className="shipment-table">
              <thead>
                <tr>
                  <th><SortButton label="Shipment ID" field="shipment_code" sortBy={sortBy} sortOrder={sortOrder} onSort={sortShipments} /></th>
                  <th>Customer</th>
                  <th>Route</th>
                  <th><SortButton label="Order date" field="order_date" sortBy={sortBy} sortOrder={sortOrder} onSort={sortShipments} /></th>
                  <th><SortButton label="Expected" field="expected_delivery_date" sortBy={sortBy} sortOrder={sortOrder} onSort={sortShipments} /></th>
                  <th><SortButton label="Status" field="delivery_status" sortBy={sortBy} sortOrder={sortOrder} onSort={sortShipments} /></th>
                  <th><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr><td colSpan="7" className="shipment-table-message">Loading shipment records...</td></tr>
                ) : listData.items.length === 0 ? (
                  <tr>
                    <td colSpan="7" className="shipment-table-message">
                      <strong>No shipment records found</strong>
                      <span>Add a shipment or import a CSV/.xlsx file to get started.</span>
                    </td>
                  </tr>
                ) : listData.items.map((shipment) => (
                  <tr key={shipment.shipment_id}>
                    <td>
                      <Link className="shipment-code-link" to={`/shipments/${shipment.shipment_id}`}>
                        {shipment.shipment_code}
                      </Link>
                    </td>
                    <td>{shipment.customer_name}</td>
                    <td>
                      <span className="shipment-route">{shipment.origin} <span aria-hidden="true">→</span> {shipment.destination}</span>
                    </td>
                    <td>{displayDate(shipment.order_date)}</td>
                    <td>{displayDate(shipment.expected_delivery_date)}</td>
                    <td>
                      <span className={`shipment-status status-${shipment.delivery_status}`}>
                        {statusLabels[shipment.delivery_status] || shipment.delivery_status}
                      </span>
                    </td>
                    <td>
                      <div className="shipment-row-actions">
                        <Link to={`/shipments/${shipment.shipment_id}`} aria-label={`View ${shipment.shipment_code}`} title="View details">
                          <Search size={15} />
                        </Link>
                        <Link to={`/shipments/${shipment.shipment_id}/edit`} aria-label={`Edit ${shipment.shipment_code}`} title="Edit shipment">
                          <Pencil size={15} />
                        </Link>
                        <button
                          type="button"
                          onClick={() => deleteShipment(shipment)}
                          aria-label={`Delete ${shipment.shipment_code}`}
                          title="Delete shipment"
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <footer className="shipment-pagination">
            <span>
              {pagination && pagination.total > 0
                ? `Page ${pagination.page} of ${pagination.total_pages}`
                : 'No results'}
            </span>
            <div>
              <button
                type="button"
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                disabled={loading || !pagination || pagination.page <= 1}
              >
                Previous
              </button>
              <button
                type="button"
                onClick={() => setPage((current) => current + 1)}
                disabled={loading || !pagination || pagination.page >= pagination.total_pages}
              >
                Next
              </button>
            </div>
          </footer>
        </section>
      )}
    </div>
  )
}
