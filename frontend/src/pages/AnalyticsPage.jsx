import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  Activity,
  AlertTriangle,
  CalendarDays,
  Clock3,
  PackageCheck,
  PackageOpen,
  RefreshCw,
  Truck,
} from 'lucide-react'
import api from '../services/api.js'

const colors = ['#4f6bed', '#8b5cf6', '#14b8a6', '#f59e0b', '#ef6b74', '#38bdf8']

function percentage(value) {
  return value == null ? '—' : `${Number(value).toFixed(1)}%`
}

function decimal(value, suffix = '') {
  return value == null
    ? '—'
    : `${Number(value).toLocaleString(undefined, {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    })}${suffix}`
}

function currencyValue(value) {
  return value == null
    ? '—'
    : Number(value).toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })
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

function AnalyticsPanel({ title, description, data, loading, children }) {
  return (
    <section className="dashboard-panel analytics-panel">
      <header className="dashboard-panel-heading">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        <Activity size={17} aria-hidden="true" />
      </header>
      {loading ? (
        <div className="dashboard-chart-loading" role="status">
          <span className="spinner" />
          <span>Loading analytics...</span>
        </div>
      ) : data.length === 0 ? (
        <div className="dashboard-chart-empty">
          <span><PackageOpen size={20} /></span>
          <strong>No shipment records</strong>
          <p>Analytics will appear when shipment data matches these filters.</p>
        </div>
      ) : (
        <div className="dashboard-chart">{children}</div>
      )}
    </section>
  )
}

function AnalyticsTable({ title, description, rows, loading, columns, emptyLabel }) {
  return (
    <section className="analytics-table-panel">
      <header className="analytics-table-heading">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        <span>{loading ? 'Updating...' : `${rows.length} records`}</span>
      </header>
      <div className="analytics-table-scroll">
        <table className="analytics-table">
          <thead>
            <tr>{columns.map((column) => <th key={column.key}>{column.label}</th>)}</tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td className="analytics-empty-cell" colSpan={columns.length}>Loading analytics...</td></tr>
            ) : rows.length === 0 ? (
              <tr><td className="analytics-empty-cell" colSpan={columns.length}>{emptyLabel}</td></tr>
            ) : rows.map((row, rowIndex) => (
              <tr key={row.id || row.route_id || row.driver_id || row.warehouse_id || row.location || rowIndex}>
                {columns.map((column) => <td key={column.key}>{column.render(row)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export default function AnalyticsPage() {
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [location, setLocation] = useState('')
  const [filters, setFilters] = useState({})
  const [refreshCount, setRefreshCount] = useState(0)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filterError, setFilterError] = useState('')

  useEffect(() => {
    let active = true
    const params = Object.fromEntries(
      Object.entries(filters).filter(([, value]) => value),
    )

    async function loadAnalytics() {
      setLoading(true)
      setError('')
      try {
        const [
          summary,
          routes,
          locations,
          drivers,
          warehouses,
          delays,
          options,
        ] = await Promise.all([
          api.get('/api/dashboard/summary', { params }),
          api.get('/api/analytics/routes', { params }),
          api.get('/api/analytics/locations', { params }),
          api.get('/api/analytics/drivers', { params }),
          api.get('/api/analytics/warehouses', { params }),
          api.get('/api/dashboard/delays', { params }),
          api.get('/api/shipments/options'),
        ])
        if (active) {
          setData({
            summary: summary.data,
            routes: routes.data.items,
            locations: locations.data.items,
            drivers: drivers.data.items,
            warehouses: warehouses.data.items,
            delayContext: delays.data.delay_context,
            availableLocations: options.data.locations,
          })
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadAnalytics()
    return () => {
      active = false
    }
  }, [filters, refreshCount])

  function applyFilters(event) {
    event.preventDefault()
    setFilterError('')
    if (startDate && endDate && startDate > endDate) {
      setFilterError('Start date must be on or before end date.')
      return
    }
    setFilters({ start_date: startDate, end_date: endDate, location })
  }

  const locations = data?.locations || []
  const routes = data?.routes || []
  const drivers = data?.drivers || []
  const warehouses = data?.warehouses || []
  const delayContext = data?.delayContext || []
  const highestDelayLocation = locations
    .filter((item) => item.delayed_shipments > 0)
    .sort((left, right) => right.delayed_shipments - left.delayed_shipments)[0]
  const bestPerformingRoute = routes
    .filter((item) => item.on_time_delivery_rate != null)
    .sort((left, right) => right.on_time_delivery_rate - left.on_time_delivery_rate)[0]

  return (
    <div className="analytics-page">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow"><Activity size={14} /> Data analysis</span>
          <h1>Logistics Analytics</h1>
          <p>Compare route, location, driver, and warehouse performance using recorded shipments.</p>
        </div>
        <button
          className="dashboard-refresh"
          type="button"
          onClick={() => setRefreshCount((count) => count + 1)}
          disabled={loading}
        >
          <RefreshCw size={16} className={loading ? 'refresh-spinning' : ''} />
          {loading ? 'Refreshing' : 'Refresh'}
        </button>
      </header>

      <form className="dashboard-filters" onSubmit={applyFilters}>
        <label>
          <span><CalendarDays size={15} /> From order date</span>
          <input
            type="date"
            value={startDate}
            max={endDate || undefined}
            onChange={(event) => setStartDate(event.target.value)}
          />
        </label>
        <label>
          <span><CalendarDays size={15} /> To order date</span>
          <input
            type="date"
            value={endDate}
            min={startDate || undefined}
            onChange={(event) => setEndDate(event.target.value)}
          />
        </label>
        <label>
          <span><Truck size={15} /> Location</span>
          <select value={location} onChange={(event) => setLocation(event.target.value)}>
            <option value="">All locations</option>
            {(data?.availableLocations || []).map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
        </label>
        <button className="dashboard-apply" type="submit" disabled={loading}>Apply filters</button>
        {filterError && <p className="dashboard-filter-error" role="alert">{filterError}</p>}
      </form>

      {error ? (
        <div className="dashboard-error" role="alert">
          <AlertTriangle size={20} />
          <div>
            <strong>Analytics could not be loaded</strong>
            <p>{error}</p>
          </div>
          <button type="button" onClick={() => setRefreshCount((count) => count + 1)}>Try again</button>
        </div>
      ) : (
        <>
          <section className="dashboard-kpi-grid" aria-label="Analytics summary">
            <MetricCard
              label="Total Shipments"
              value={loading && !data ? '—' : Number(data?.summary.total_shipments || 0).toLocaleString()}
              detail="In selected period"
              icon={PackageOpen}
              tone="blue"
            />
            <MetricCard
              label="Delivered"
              value={loading && !data ? '—' : Number(data?.summary.delivered_shipments || 0).toLocaleString()}
              detail="Marked delivered"
              icon={PackageCheck}
              tone="green"
            />
            <MetricCard
              label="On-Time Rate"
              value={loading && !data ? '—' : percentage(data?.summary.on_time_delivery_rate)}
              detail="Of delivered shipments with actual dates"
              icon={Activity}
              tone="teal"
            />
            <MetricCard
              label="Delayed"
              value={loading && !data ? '—' : Number(data?.summary.delayed_shipments || 0).toLocaleString()}
              detail="Marked delayed"
              icon={Clock3}
              tone="orange"
            />
          </section>

          <section className="analytics-observations" aria-label="Data observations">
            <article>
              <span className="observation-icon orange"><AlertTriangle size={17} /></span>
              <div>
                <small>Highest recorded delay count</small>
                <strong>{highestDelayLocation ? highestDelayLocation.location : 'No delayed shipments in this selection'}</strong>
                {highestDelayLocation && <span>{highestDelayLocation.delayed_shipments.toLocaleString()} delayed shipments</span>}
              </div>
            </article>
            <article>
              <span className="observation-icon blue"><Activity size={17} /></span>
              <div>
                <small>Highest on-time route rate</small>
                <strong>{bestPerformingRoute ? `${bestPerformingRoute.origin} to ${bestPerformingRoute.destination}` : 'No completed route data yet'}</strong>
                {bestPerformingRoute && <span>{percentage(bestPerformingRoute.on_time_delivery_rate)} on time</span>}
              </div>
            </article>
          </section>

          <section className="dashboard-chart-grid analytics-chart-grid" aria-label="Logistics analytics charts">
            <AnalyticsPanel
              title="Location Delivery Performance"
              description="On-time delivery rate by route endpoint"
              data={locations}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={locations.slice(0, 10)} layout="vertical" margin={{ left: 18 }}>
                  <CartesianGrid stroke="#edf1f7" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tickFormatter={(value) => `${value}%`} tickLine={false} axisLine={false} />
                  <YAxis type="category" dataKey="location" width={95} tickLine={false} axisLine={false} />
                  <Tooltip formatter={(value) => percentage(value)} />
                  <Bar dataKey="on_time_delivery_rate" name="On-time rate" fill="#4f6bed" radius={[0, 5, 5, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </AnalyticsPanel>

            <AnalyticsPanel
              title="Route Efficiency"
              description="On-time rate across routes with shipment history"
              data={routes}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={routes.slice(0, 10)} layout="vertical" margin={{ left: 24 }}>
                  <CartesianGrid stroke="#edf1f7" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tickFormatter={(value) => `${value}%`} tickLine={false} axisLine={false} />
                  <YAxis
                    type="category"
                    dataKey="route_name"
                    width={140}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(value) => value.length > 22 ? `${value.slice(0, 22)}…` : value}
                  />
                  <Tooltip />
                  <Bar dataKey="on_time_delivery_rate" name="On-time rate" fill="#8b5cf6" radius={[0, 5, 5, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </AnalyticsPanel>

            <AnalyticsPanel
              title="Recorded Delay Conditions"
              description="Traffic and weather conditions logged for delayed shipments"
              data={delayContext}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={delayContext} dataKey="shipment_count" nameKey="label" innerRadius={58} outerRadius={92} paddingAngle={3}>
                    {delayContext.map((item, index) => (
                      <Cell key={item.label} fill={colors[index % colors.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend verticalAlign="bottom" height={32} />
                </PieChart>
              </ResponsiveContainer>
            </AnalyticsPanel>

            <AnalyticsPanel
              title="Average Delivery Time by Location"
              description="Completed delivery days from dispatch or order date"
              data={locations}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={locations.slice(0, 10)} layout="vertical" margin={{ left: 18 }}>
                  <CartesianGrid stroke="#edf1f7" horizontal={false} />
                  <XAxis type="number" tickFormatter={(value) => `${value} d`} tickLine={false} axisLine={false} />
                  <YAxis type="category" dataKey="location" width={95} tickLine={false} axisLine={false} />
                  <Tooltip formatter={(value) => decimal(value, ' days')} />
                  <Bar dataKey="average_delivery_time_days" name="Average delivery time" fill="#14b8a6" radius={[0, 5, 5, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </AnalyticsPanel>
          </section>

          <div className="analytics-tables">
            <AnalyticsTable
              title="Route Performance"
              description="Delayed shipments, completion, timing, distance, and cost"
              rows={routes}
              loading={loading}
              emptyLabel="No route shipment data for these filters."
              columns={[
                { key: 'route', label: 'Route', render: (row) => `${row.origin} → ${row.destination}` },
                { key: 'shipments', label: 'Shipments', render: (row) => row.shipment_count.toLocaleString() },
                { key: 'delayed', label: 'Delayed', render: (row) => row.delayed_shipments.toLocaleString() },
                { key: 'on_time', label: 'On time', render: (row) => percentage(row.on_time_delivery_rate) },
                { key: 'days', label: 'Avg days', render: (row) => decimal(row.average_delivery_time_days) },
                { key: 'distance', label: 'Avg km', render: (row) => decimal(row.average_distance_km) },
                { key: 'cost', label: 'Avg cost', render: (row) => currencyValue(row.average_delivery_cost) },
              ]}
            />
            <AnalyticsTable
              title="Driver Performance"
              description="Shipment outcomes by assigned driver"
              rows={drivers}
              loading={loading}
              emptyLabel="No assigned drivers with shipment history."
              columns={[
                { key: 'driver', label: 'Driver', render: (row) => `${row.driver_code} — ${row.driver_name}` },
                { key: 'shipments', label: 'Shipments', render: (row) => row.shipment_count.toLocaleString() },
                { key: 'delivered', label: 'Delivered', render: (row) => row.delivered_shipments.toLocaleString() },
                { key: 'delayed', label: 'Delayed', render: (row) => row.delayed_shipments.toLocaleString() },
                { key: 'on_time', label: 'On time', render: (row) => percentage(row.on_time_delivery_rate) },
                { key: 'days', label: 'Avg days', render: (row) => decimal(row.average_delivery_time_days) },
              ]}
            />
            <AnalyticsTable
              title="Warehouse Performance"
              description="Delivery outcomes and processing time by warehouse"
              rows={warehouses}
              loading={loading}
              emptyLabel="No assigned warehouses with shipment history."
              columns={[
                { key: 'warehouse', label: 'Warehouse', render: (row) => `${row.warehouse_code} — ${row.warehouse_name}` },
                { key: 'city', label: 'City', render: (row) => row.city },
                { key: 'shipments', label: 'Shipments', render: (row) => row.shipment_count.toLocaleString() },
                { key: 'delayed', label: 'Delayed', render: (row) => row.delayed_shipments.toLocaleString() },
                { key: 'on_time', label: 'On time', render: (row) => percentage(row.on_time_delivery_rate) },
                { key: 'processing', label: 'Avg processing', render: (row) => decimal(row.average_processing_hours, ' h') },
              ]}
            />
          </div>
          <p className="analytics-data-note">
            Location counts include a shipment at both its origin and destination. Delay conditions are recorded associations, not causal findings.
          </p>
        </>
      )}
    </div>
  )
}
