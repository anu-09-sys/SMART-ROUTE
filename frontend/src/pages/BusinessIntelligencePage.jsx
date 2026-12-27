import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Building2,
  CalendarDays,
  Coins,
  Info,
  Lightbulb,
  MapPin,
  PackageCheck,
  PackageOpen,
  RefreshCw,
  Route,
  Warehouse,
} from 'lucide-react'
import api from '../services/api.js'

function percentage(value) {
  return value == null ? '—' : `${Number(value).toFixed(1)}%`
}

function count(value) {
  return Number(value || 0).toLocaleString()
}

function points(value) {
  return value == null ? '—' : `${value > 0 ? '+' : ''}${Number(value).toFixed(1)} pp`
}

function periodLabel(period) {
  if (!period) return 'No comparison period'
  return `${period.start_date} – ${period.end_date}`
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

function InsightCard({ insight }) {
  const isPositive = insight.severity === 'positive'
  const isOpportunity = insight.severity === 'opportunity'
  const Icon = isPositive
    ? ArrowUpRight
    : isOpportunity
      ? Coins
      : insight.type === 'warehouse_processing'
        ? Warehouse
        : insight.type === 'underperforming_route'
          ? Route
          : insight.type === 'location_delay_increase'
            ? MapPin
            : AlertTriangle

  return (
    <article className={`bi-insight-card ${insight.severity}`}>
      <span className="bi-insight-icon"><Icon size={18} /></span>
      <div className="bi-insight-copy">
        <div className="bi-insight-heading">
          <h3>{insight.title}</h3>
          <span>{isOpportunity ? 'Comparison' : isPositive ? 'Improvement' : 'Review'}</span>
        </div>
        <p>{insight.message}</p>
        {insight.type === 'route_cost_comparison' && (
          <small>Based on recorded averages; route changes may not produce these savings.</small>
        )}
      </div>
    </article>
  )
}

function ComparisonTable({ title, description, columns, rows, emptyMessage, loading }) {
  return (
    <section className="bi-table-panel">
      <header className="bi-table-heading">
        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
        <span>{rows.length} records</span>
      </header>
      <div className="analytics-table-scroll">
        <table className="analytics-table">
          <thead>
            <tr>{columns.map((column) => <th key={column.key}>{column.label}</th>)}</tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td className="analytics-empty-cell" colSpan={columns.length}>Loading comparison data...</td></tr>
            ) : rows.length === 0 ? (
              <tr><td className="analytics-empty-cell" colSpan={columns.length}>{emptyMessage}</td></tr>
            ) : rows.map((row, index) => (
              <tr key={row.location || row.route_id || row.warehouse_id || index}>
                {columns.map((column) => (
                  <td key={column.key}>{column.render(row)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export default function BusinessIntelligencePage() {
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [location, setLocation] = useState('')
  const [filters, setFilters] = useState({})
  const [refreshCount, setRefreshCount] = useState(0)
  const [data, setData] = useState(null)
  const [availableLocations, setAvailableLocations] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filterError, setFilterError] = useState('')

  useEffect(() => {
    let active = true
    const params = Object.fromEntries(
      Object.entries(filters).filter(([, value]) => value),
    )

    async function loadInsights() {
      setLoading(true)
      setError('')
      try {
        const [insights, options] = await Promise.all([
          api.get('/api/business-intelligence', { params }),
          api.get('/api/shipments/options'),
        ])
        if (active) {
          setData(insights.data)
          setAvailableLocations(options.data.locations || [])
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadInsights()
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

  const current = data?.current_summary
  const previous = data?.previous_summary
  const currentRate = current?.on_time_delivery_rate
  const previousRate = previous?.on_time_delivery_rate
  const rateChange = currentRate == null || previousRate == null
    ? null
    : currentRate - previousRate
  const insights = data?.insights || []
  const locationRows = [...(data?.location_comparisons || [])]
    .sort((left, right) => (right.change_percentage_points || 0) - (left.change_percentage_points || 0))
  const routeRows = [...(data?.route_comparisons || [])]
    .sort((left, right) => (right.gap_from_overall_percentage_points || 0) - (left.gap_from_overall_percentage_points || 0))
  const warehouseRows = [...(data?.warehouse_comparisons || [])]
    .sort((left, right) => (right.processing_vs_network_ratio || 0) - (left.processing_vs_network_ratio || 0))

  return (
    <div className="business-intelligence-page">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow"><Lightbulb size={14} /> Business intelligence</span>
          <h1>Operational Insights</h1>
          <p>Evidence-based comparisons from recorded shipment, route, and warehouse data.</p>
        </div>
        <button
          className="dashboard-refresh"
          type="button"
          onClick={() => setRefreshCount((value) => value + 1)}
          disabled={loading}
        >
          <RefreshCw size={16} className={loading ? 'refresh-spinning' : ''} />
          {loading ? 'Refreshing' : 'Refresh'}
        </button>
      </header>

      <form className="dashboard-filters" onSubmit={applyFilters}>
        <label>
          <span><CalendarDays size={15} /> From order date</span>
          <input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} />
        </label>
        <label>
          <span><CalendarDays size={15} /> To order date</span>
          <input type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} />
        </label>
        <label>
          <span><MapPin size={15} /> Location</span>
          <select value={location} onChange={(event) => setLocation(event.target.value)}>
            <option value="">All locations</option>
            {availableLocations.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
        </label>
        <button className="dashboard-apply" type="submit" disabled={loading}>
          <Activity size={15} /> Apply filters
        </button>
        {filterError && <p className="dashboard-filter-error" role="alert">{filterError}</p>}
      </form>

      {error && (
        <div className="dashboard-error" role="alert">
          <AlertTriangle size={20} />
          <div><strong>Business insights could not be loaded</strong><p>{error}</p></div>
          <button type="button" onClick={() => setRefreshCount((value) => value + 1)}>Retry</button>
        </div>
      )}

      <div className="bi-period-banner">
        <span><CalendarDays size={15} /> Current period: <strong>{periodLabel(data?.periods?.current)}</strong></span>
        <span>Compared with: <strong>{periodLabel(data?.periods?.previous)}</strong></span>
      </div>

      <section className="dashboard-kpi-grid bi-kpi-grid" aria-label="Business intelligence summary">
        <MetricCard
          label="On-time delivery"
          value={percentage(currentRate)}
          detail={`Previous period: ${percentage(previousRate)}`}
          icon={PackageCheck}
          tone="blue"
        />
        <MetricCard
          label="On-time rate change"
          value={points(rateChange)}
          detail="Current period versus previous"
          icon={rateChange == null || rateChange === 0 ? Activity : rateChange > 0 ? ArrowUpRight : ArrowDownRight}
          tone={rateChange == null || rateChange === 0 ? 'blue' : rateChange > 0 ? 'green' : 'orange'}
        />
        <MetricCard
          label="Shipment delay rate"
          value={percentage(current?.delay_rate)}
          detail={`${count(current?.delayed_shipments)} delayed of ${count(current?.shipment_count)} shipments`}
          icon={AlertTriangle}
          tone="red"
        />
        <MetricCard
          label="Current shipments"
          value={count(current?.shipment_count)}
          detail={`${count(current?.completed_shipments)} with completed delivery dates`}
          icon={Building2}
          tone="purple"
        />
      </section>

      <div className="bi-data-note">
        <Info size={15} />
        <span>
          Insights use explainable comparison rules, not a generative AI model. Delay rate counts delayed
          shipments and delivered-late shipments against all shipments in the period. Location and route
          flags require minimum samples; cost gaps are historical comparisons, not guaranteed savings.
        </span>
      </div>

      <section className="bi-insights-section">
        <div className="dashboard-section-title">
          <div>
            <h2>Generated business insights</h2>
            <p>Rules are evaluated against the current period and its equal-length preceding period.</p>
          </div>
          <span><Lightbulb size={14} /> {insights.length} findings</span>
        </div>
        {loading ? (
          <div className="dashboard-chart-loading" role="status"><span className="spinner" /><span>Analyzing shipment history...</span></div>
        ) : !data?.has_data ? (
          <div className="bi-empty-state">
            <PackageOpen size={22} />
            <strong>No shipment records in this period</strong>
            <p>Try a different date range or location. No sample values are used.</p>
          </div>
        ) : insights.length === 0 ? (
          <div className="bi-empty-state">
            <PackageCheck size={22} />
            <strong>No recommendations met the comparison rules</strong>
            <p>More shipment history may be needed for reliable location, route, or warehouse comparisons.</p>
          </div>
        ) : (
          <div className="bi-insights-grid">
            {insights.map((insight, index) => (
              <InsightCard key={`${insight.type}-${index}`} insight={insight} />
            ))}
          </div>
        )}
      </section>

      <div className="bi-comparison-grid">
        <ComparisonTable
          title="Location delay trends"
          description="Delay-rate change by location; both periods need at least three shipments for a finding."
          rows={locationRows}
          loading={loading}
          emptyMessage="No location history matches the selected period."
          columns={[
            { key: 'location', label: 'Location', render: (row) => row.location },
            { key: 'previous', label: 'Previous delay rate', render: (row) => percentage(row.previous_delay_rate) },
            { key: 'previous_count', label: 'Previous N', render: (row) => count(row.previous_shipments) },
            { key: 'current', label: 'Current delay rate', render: (row) => percentage(row.current_delay_rate) },
            { key: 'current_count', label: 'Current N', render: (row) => count(row.current_shipments) },
            { key: 'change', label: 'Change', render: (row) => points(row.change_percentage_points) },
          ]}
        />
        <ComparisonTable
          title="Route performance"
          description="Route on-time rate compared with the current overall rate."
          rows={routeRows}
          loading={loading}
          emptyMessage="No route performance data matches the selected period."
          columns={[
            { key: 'route', label: 'Route', render: (row) => `${row.origin} → ${row.destination}` },
            { key: 'completed', label: 'Completed', render: (row) => count(row.completed_shipments) },
            { key: 'rate', label: 'On-time', render: (row) => percentage(row.on_time_delivery_rate) },
            { key: 'gap', label: 'Below average', render: (row) => points(row.gap_from_overall_percentage_points) },
          ]}
        />
        <ComparisonTable
          title="Warehouse processing"
          description="Recorded processing time versus the shipment-weighted network average."
          rows={warehouseRows}
          loading={loading}
          emptyMessage="No warehouse processing data matches the selected period."
          columns={[
            { key: 'warehouse', label: 'Warehouse', render: (row) => row.warehouse_name },
            { key: 'measured', label: 'Measurements', render: (row) => count(row.processing_sample_count) },
            { key: 'processing', label: 'Avg. hours', render: (row) => row.average_processing_hours == null ? '—' : Number(row.average_processing_hours).toFixed(1) },
            { key: 'network', label: 'Vs. network', render: (row) => row.processing_vs_network_ratio == null ? '—' : `${Number(row.processing_vs_network_ratio).toFixed(2)}×` },
          ]}
        />
        <ComparisonTable
          title="Recorded cost comparisons"
          description="Same-corridor routes with comparable on-time results; no savings are guaranteed."
          rows={data?.cost_opportunities || []}
          loading={loading}
          emptyMessage="No suitable same-corridor cost comparison is available."
          columns={[
            { key: 'corridor', label: 'Corridor', render: (row) => `${row.origin} → ${row.destination}` },
            { key: 'alternative', label: 'Lower-cost route', render: (row) => row.lower_cost_route },
            { key: 'low_cost', label: 'Lower avg. cost', render: (row) => Number(row.lower_average_cost).toLocaleString(undefined, { maximumFractionDigits: 2 }) },
            { key: 'high_cost', label: 'Higher avg. cost', render: (row) => Number(row.higher_average_cost).toLocaleString(undefined, { maximumFractionDigits: 2 }) },
            { key: 'gap', label: 'Historical gap', render: (row) => Number(row.estimated_cost_gap).toLocaleString(undefined, { maximumFractionDigits: 2 }) },
            { key: 'count', label: 'Higher-cost shipments', render: (row) => count(row.shipment_count) },
          ]}
        />
      </div>
    </div>
  )
}
