import { useEffect, useState } from 'react'
import {
  Area,
  AreaChart,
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
  ArrowUpRight,
  Boxes,
  CalendarDays,
  Clock3,
  Coins,
  PackageCheck,
  PackageOpen,
  RefreshCw,
  Truck,
} from 'lucide-react'
import api from '../services/api.js'

const chartColors = ['#4f6bed', '#8b5cf6', '#14b8a6', '#f59e0b', '#ef6b74', '#38bdf8']

function formatCount(value) {
  return Number(value || 0).toLocaleString()
}

function formatRate(value) {
  return value == null ? '—' : `${Number(value).toFixed(1)}%`
}

function formatDecimal(value, suffix = '') {
  return value == null ? '—' : `${Number(value).toLocaleString(undefined, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  })}${suffix}`
}

function KpiCard({ label, value, detail, icon: Icon, tone }) {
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

function ChartPanel({ title, description, data, loading, children }) {
  return (
    <section className="dashboard-panel">
      <header className="dashboard-panel-heading">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        <ArrowUpRight size={17} aria-hidden="true" />
      </header>
      {loading ? (
        <div className="dashboard-chart-loading" role="status">
          <span className="spinner" />
          <span>Loading chart data...</span>
        </div>
      ) : data.length === 0 ? (
        <div className="dashboard-chart-empty">
          <span><Boxes size={20} /></span>
          <strong>No shipment data yet</strong>
          <p>Metrics will appear here when shipment records are available.</p>
        </div>
      ) : (
        <div className="dashboard-chart">{children}</div>
      )}
    </section>
  )
}

export default function DashboardPage() {
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [location, setLocation] = useState('')
  const [appliedFilters, setAppliedFilters] = useState({})
  const [refreshCount, setRefreshCount] = useState(0)
  const [dashboard, setDashboard] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filterError, setFilterError] = useState('')

  useEffect(() => {
    let active = true
    const params = Object.fromEntries(
      Object.entries(appliedFilters).filter(([, value]) => value),
    )

    async function loadDashboard() {
      setLoading(true)
      setError('')
      try {
        const [summary, performance, delays] = await Promise.all([
          api.get('/api/dashboard/summary', { params }),
          api.get('/api/dashboard/performance', { params }),
          api.get('/api/dashboard/delays', { params }),
        ])
        if (active) {
          setDashboard({
            summary: summary.data,
            performance: performance.data,
            delays: delays.data,
          })
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadDashboard()
    return () => {
      active = false
    }
  }, [appliedFilters, refreshCount])

  function applyFilters(event) {
    event.preventDefault()
    setFilterError('')
    if (startDate && endDate && startDate > endDate) {
      setFilterError('Start date must be on or before end date.')
      return
    }
    setAppliedFilters({
      start_date: startDate,
      end_date: endDate,
      location,
    })
  }

  const summary = dashboard?.summary
  const performance = dashboard?.performance
  const delays = dashboard?.delays
  const monthlyPerformance = performance?.monthly_performance || []
  const statusDistribution = performance?.status_distribution || []
  const routePerformance = performance?.route_performance || []
  const costAnalysis = performance?.cost_analysis || []
  const driverPerformance = performance?.driver_performance || []
  const warehousePerformance = performance?.warehouse_performance || []
  const locationDelays = delays?.location_delays || []
  const delayContext = delays?.delay_context || []

  return (
    <>
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow"><Activity size={14} /> Operations overview</span>
          <h1>Logistics Dashboard</h1>
          <p>Monitor delivery performance and operational risk across your network.</p>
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
          <span><CalendarDays size={15} /> From</span>
          <input
            type="date"
            value={startDate}
            max={endDate || undefined}
            onChange={(event) => setStartDate(event.target.value)}
          />
        </label>
        <label>
          <span><CalendarDays size={15} /> To</span>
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
            {(performance?.locations || []).map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
        </label>
        <button className="dashboard-apply" type="submit" disabled={loading}>
          Apply filters
        </button>
        {filterError && <p className="dashboard-filter-error" role="alert">{filterError}</p>}
      </form>

      {error ? (
        <div className="dashboard-error" role="alert">
          <AlertTriangle size={20} />
          <div>
            <strong>Dashboard data could not be loaded</strong>
            <p>{error}</p>
          </div>
          <button type="button" onClick={() => setRefreshCount((count) => count + 1)}>
            Try again
          </button>
        </div>
      ) : (
        <>
          <section className="dashboard-kpi-grid" aria-label="Shipment key performance indicators">
            <KpiCard
              label="Total Shipments"
              value={loading && !summary ? '—' : formatCount(summary?.total_shipments)}
              detail="In selected period"
              icon={PackageOpen}
              tone="blue"
            />
            <KpiCard
              label="Delivered"
              value={loading && !summary ? '—' : formatCount(summary?.delivered_shipments)}
              detail="Marked delivered"
              icon={PackageCheck}
              tone="green"
            />
            <KpiCard
              label="Delayed"
              value={loading && !summary ? '—' : formatCount(summary?.delayed_shipments)}
              detail="Marked delayed"
              icon={Clock3}
              tone="orange"
            />
            <KpiCard
              label="In Transit"
              value={loading && !summary ? '—' : formatCount(summary?.in_transit_shipments)}
              detail="Currently moving"
              icon={Truck}
              tone="purple"
            />
            <KpiCard
              label="On-Time Delivery"
              value={loading && !summary ? '—' : formatRate(summary?.on_time_delivery_rate)}
              detail="Of deliveries with actual dates"
              icon={Activity}
              tone="teal"
            />
            <KpiCard
              label="Average Delivery Time"
              value={loading && !summary ? '—' : formatDecimal(summary?.average_delivery_time_days, ' days')}
              detail="Dispatch to delivery"
              icon={CalendarDays}
              tone="indigo"
            />
            <KpiCard
              label="Average Delivery Cost"
              value={loading && !summary ? '—' : formatDecimal(summary?.average_delivery_cost)}
              detail="Per shipment"
              icon={Coins}
              tone="pink"
            />
            <KpiCard
              label="High-Risk Shipments"
              value={loading && !summary ? '—' : formatCount(summary?.high_risk_shipments)}
              detail="Open shipments past ETA"
              icon={AlertTriangle}
              tone="red"
            />
          </section>

          <div className="dashboard-section-title">
            <div>
              <h2>Performance insights</h2>
              <p>Shipment and delivery trends from your database.</p>
            </div>
            <span><Activity size={15} /> Live data</span>
          </div>

          <section className="dashboard-chart-grid" aria-label="Shipment performance charts">
            <ChartPanel
              title="Monthly Delivery Performance"
              description="Completed on-time and late deliveries by order month"
              data={monthlyPerformance}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={monthlyPerformance}>
                  <defs>
                    <linearGradient id="onTimeFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#4f6bed" stopOpacity={0.22} />
                      <stop offset="95%" stopColor="#4f6bed" stopOpacity={0} />
                    </linearGradient>
                    <linearGradient id="lateFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.18} />
                      <stop offset="95%" stopColor="#f59e0b" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#edf1f7" vertical={false} />
                  <XAxis dataKey="month" tickLine={false} axisLine={false} />
                  <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
                  <Tooltip />
                  <Legend />
                  <Area type="monotone" dataKey="on_time_shipments" name="On time" stroke="#4f6bed" fill="url(#onTimeFill)" strokeWidth={2} />
                  <Area type="monotone" dataKey="late_shipments" name="Late" stroke="#f59e0b" fill="url(#lateFill)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Shipment Status"
              description="Current shipment distribution"
              data={statusDistribution}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={statusDistribution}
                    dataKey="shipment_count"
                    nameKey="status"
                    innerRadius={62}
                    outerRadius={94}
                    paddingAngle={3}
                  >
                    {statusDistribution.map((entry, index) => (
                      <Cell key={entry.status} fill={chartColors[index % chartColors.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend verticalAlign="bottom" height={32} />
                </PieChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Location-Wise Delay Analysis"
              description="Delayed shipments grouped by destination"
              data={locationDelays}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={locationDelays} layout="vertical" margin={{ left: 16 }}>
                  <CartesianGrid stroke="#edf1f7" horizontal={false} />
                  <XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false} />
                  <YAxis type="category" dataKey="location" width={90} tickLine={false} axisLine={false} />
                  <Tooltip />
                  <Bar dataKey="delayed_shipments" name="Delayed shipments" fill="#ef6b74" radius={[0, 5, 5, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Route Performance"
              description="On-time delivery rate by route"
              data={routePerformance}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={routePerformance} margin={{ bottom: 34 }}>
                  <CartesianGrid stroke="#edf1f7" vertical={false} />
                  <XAxis dataKey="route" angle={-18} textAnchor="end" interval={0} height={54} tickLine={false} axisLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(value) => `${value}%`} tickLine={false} axisLine={false} />
                  <Tooltip formatter={(value) => formatRate(value)} />
                  <Bar dataKey="on_time_rate" name="On-time rate" fill="#8b5cf6" radius={[5, 5, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Delivery Cost Analysis"
              description="Total transportation cost by order month"
              data={costAnalysis}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={costAnalysis}>
                  <defs>
                    <linearGradient id="costFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#14b8a6" stopOpacity={0.2} />
                      <stop offset="95%" stopColor="#14b8a6" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="#edf1f7" vertical={false} />
                  <XAxis dataKey="month" tickLine={false} axisLine={false} />
                  <YAxis tickLine={false} axisLine={false} />
                  <Tooltip />
                  <Area type="monotone" dataKey="total_cost" name="Total cost" stroke="#14b8a6" fill="url(#costFill)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Driver Performance"
              description="On-time delivery rate for assigned drivers"
              data={driverPerformance}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={driverPerformance} margin={{ bottom: 34 }}>
                  <CartesianGrid stroke="#edf1f7" vertical={false} />
                  <XAxis dataKey="driver" angle={-18} textAnchor="end" interval={0} height={54} tickLine={false} axisLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(value) => `${value}%`} tickLine={false} axisLine={false} />
                  <Tooltip formatter={(value) => formatRate(value)} />
                  <Bar dataKey="on_time_rate" name="On-time rate" fill="#38bdf8" radius={[5, 5, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Warehouse Performance"
              description="On-time delivery rate by dispatch warehouse"
              data={warehousePerformance}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={warehousePerformance} margin={{ bottom: 34 }}>
                  <CartesianGrid stroke="#edf1f7" vertical={false} />
                  <XAxis dataKey="warehouse" angle={-18} textAnchor="end" interval={0} height={54} tickLine={false} axisLine={false} />
                  <YAxis domain={[0, 100]} tickFormatter={(value) => `${value}%`} tickLine={false} axisLine={false} />
                  <Tooltip formatter={(value) => formatRate(value)} />
                  <Bar dataKey="on_time_rate" name="On-time rate" fill="#f59e0b" radius={[5, 5, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartPanel>

            <ChartPanel
              title="Delay Reason Distribution"
              description="Recorded traffic and weather conditions for delayed shipments"
              data={delayContext}
              loading={loading}
            >
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={delayContext}
                    dataKey="shipment_count"
                    nameKey="label"
                    innerRadius={58}
                    outerRadius={92}
                    paddingAngle={3}
                  >
                    {delayContext.map((entry, index) => (
                      <Cell key={entry.label} fill={chartColors[index % chartColors.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend verticalAlign="bottom" height={32} />
                </PieChart>
              </ResponsiveContainer>
            </ChartPanel>
          </section>
          <p className="dashboard-data-note">
            Delay context shows recorded conditions associated with delayed shipments; it does not imply causation.
          </p>
        </>
      )}
    </>
  )
}
