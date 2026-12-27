import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  CalendarDays,
  Clock3,
  MapPin,
  RefreshCw,
  Route as RouteIcon,
  Search,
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

function RouteChart({ routes, loading }) {
  const completedRoutes = routes.filter((route) => route.on_time_delivery_rate != null)

  return (
    <section className="dashboard-panel">
      <header className="dashboard-panel-heading">
        <div>
          <h2>Route On-Time Comparison</h2>
          <p>Completed deliveries with actual delivery dates</p>
        </div>
        <Activity size={17} aria-hidden="true" />
      </header>
      {loading ? (
        <div className="dashboard-chart-loading" role="status">
          <span className="spinner" />
          <span>Loading route performance...</span>
        </div>
      ) : completedRoutes.length === 0 ? (
        <div className="dashboard-chart-empty">
          <span><RouteIcon size={20} /></span>
          <strong>{routes.length === 0 ? 'No route shipment history' : 'No completed shipment history'}</strong>
          <p>{routes.length === 0
            ? 'Route comparisons appear after shipments are recorded.'
            : 'On-time comparisons appear after completed shipments have actual delivery dates.'}</p>
        </div>
      ) : (
        <div className="dashboard-chart">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={completedRoutes.slice(0, 10)} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid stroke="#edf1f7" horizontal={false} />
              <XAxis type="number" domain={[0, 100]} tickFormatter={(value) => `${value}%`} tickLine={false} axisLine={false} />
              <YAxis
                type="category"
                dataKey="route_name"
                width={145}
                tickLine={false}
                axisLine={false}
                tickFormatter={(value) => value.length > 23 ? `${value.slice(0, 23)}…` : value}
              />
              <Tooltip formatter={(value) => percentage(value)} />
              <Bar dataKey="on_time_delivery_rate" name="On-time rate" fill="#4f6bed" radius={[0, 5, 5, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}

function RouteSchematic({ route }) {
  if (!route) {
    return (
      <div className="route-schematic-empty">
        <RouteIcon size={22} />
        <span>Select a route to inspect its corridor.</span>
      </div>
    )
  }

  return (
    <div className="route-schematic" aria-label={`Schematic route from ${route.origin} to ${route.destination}`}>
      <div className="route-schematic-point">
        <span className="route-schematic-marker origin" />
        <small>ORIGIN</small>
        <strong>{route.origin}</strong>
      </div>
      <div className="route-schematic-path" aria-hidden="true">
        <span className="route-schematic-dash" />
        <RouteIcon size={18} />
      </div>
      <div className="route-schematic-point destination">
        <span className="route-schematic-marker destination" />
        <small>DESTINATION</small>
        <strong>{route.destination}</strong>
      </div>
      <p>{decimal(route.average_distance_km)} km average shipment distance · schematic, not to scale</p>
    </div>
  )
}

export default function RoutesPage() {
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [location, setLocation] = useState('')
  const [filters, setFilters] = useState({})
  const [search, setSearch] = useState('')
  const [refreshCount, setRefreshCount] = useState(0)
  const [routes, setRoutes] = useState([])
  const [locations, setLocations] = useState([])
  const [selectedRouteId, setSelectedRouteId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filterError, setFilterError] = useState('')

  useEffect(() => {
    let active = true
    const params = Object.fromEntries(
      Object.entries(filters).filter(([, value]) => value),
    )

    async function loadRoutes() {
      setLoading(true)
      setError('')
      try {
        const [routesResponse, optionsResponse] = await Promise.all([
          api.get('/api/analytics/routes', { params }),
          api.get('/api/shipments/options'),
        ])
        if (active) {
          const routeItems = routesResponse.data.items
          setRoutes(routeItems)
          setLocations(optionsResponse.data.locations)
          setSelectedRouteId((current) => (
            routeItems.some((route) => route.route_id === current)
              ? current
              : routeItems[0]?.route_id || null
          ))
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadRoutes()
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

  const visibleRoutes = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return routes
    return routes.filter((route) => [
      route.route_name,
      route.route_code,
      route.origin,
      route.destination,
    ].some((value) => value?.toLowerCase().includes(query)))
  }, [routes, search])

  const selectedRoute = visibleRoutes.find((route) => route.route_id === selectedRouteId)
    || visibleRoutes[0]
    || null
  const totalShipments = routes.reduce((total, route) => total + route.shipment_count, 0)
  const delayedShipments = routes.reduce((total, route) => total + route.delayed_shipments, 0)
  const availableRates = routes.filter((route) => route.on_time_delivery_rate != null)
  const averageOnTimeRate = availableRates.length
    ? availableRates.reduce((total, route) => total + route.on_time_delivery_rate, 0) / availableRates.length
    : null
  const bottleneckRoute = routes
    .filter((route) => route.delayed_shipments > 0)
    .slice()
    .sort((left, right) => right.delayed_shipments - left.delayed_shipments)[0]
  const bestRoute = availableRates
    .slice()
    .sort((left, right) => right.on_time_delivery_rate - left.on_time_delivery_rate)[0]
  const alternatives = selectedRoute
    ? routes
      .filter((route) => (
        route.route_id !== selectedRoute.route_id
        && route.origin.toLowerCase() === selectedRoute.origin.toLowerCase()
        && route.destination.toLowerCase() === selectedRoute.destination.toLowerCase()
      ))
      .sort((left, right) => (
        (right.on_time_delivery_rate ?? -1) - (left.on_time_delivery_rate ?? -1)
      ))
    : []

  return (
    <div className="routes-page">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow"><RouteIcon size={14} /> Route intelligence</span>
          <h1>Route Analysis</h1>
          <p>Compare delivery performance and identify corridors with recurring delays.</p>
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
          <input type="date" value={startDate} max={endDate || undefined} onChange={(event) => setStartDate(event.target.value)} />
        </label>
        <label>
          <span><CalendarDays size={15} /> To order date</span>
          <input type="date" value={endDate} min={startDate || undefined} onChange={(event) => setEndDate(event.target.value)} />
        </label>
        <label>
          <span><MapPin size={15} /> Location</span>
          <select value={location} onChange={(event) => setLocation(event.target.value)}>
            <option value="">All locations</option>
            {locations.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
        </label>
        <button className="dashboard-apply" type="submit" disabled={loading}>Apply filters</button>
        {filterError && <p className="dashboard-filter-error" role="alert">{filterError}</p>}
      </form>

      {error ? (
        <div className="dashboard-error" role="alert">
          <AlertTriangle size={20} />
          <div><strong>Route analysis could not be loaded</strong><p>{error}</p></div>
          <button type="button" onClick={() => setRefreshCount((count) => count + 1)}>Try again</button>
        </div>
      ) : (
        <>
          <section className="dashboard-kpi-grid" aria-label="Route performance summary">
            <MetricCard label="Routes Analyzed" value={loading && routes.length === 0 ? '—' : routes.length.toLocaleString()} detail="With shipment history" icon={RouteIcon} tone="blue" />
            <MetricCard label="Shipments" value={loading && routes.length === 0 ? '—' : totalShipments.toLocaleString()} detail="Across filtered routes" icon={Truck} tone="green" />
            <MetricCard label="Late or Delayed" value={loading && routes.length === 0 ? '—' : delayedShipments.toLocaleString()} detail="Recorded late or delayed outcomes" icon={AlertTriangle} tone="orange" />
            <MetricCard label="Average Route On-Time" value={loading && routes.length === 0 ? '—' : percentage(averageOnTimeRate)} detail="Average of routes with completed data" icon={Clock3} tone="teal" />
          </section>

          <section className="route-observations" aria-label="Route observations">
            <article>
              <span className="observation-icon orange"><AlertTriangle size={17} /></span>
              <div>
                <small>Highest recorded delay count</small>
                <strong>{bottleneckRoute ? bottleneckRoute.route_name : 'No delayed routes in this selection'}</strong>
                {bottleneckRoute && <span>{bottleneckRoute.delayed_shipments.toLocaleString()} delayed or late shipments</span>}
              </div>
            </article>
            <article>
              <span className="observation-icon blue"><Activity size={17} /></span>
              <div>
                <small>Best on-time route</small>
                <strong>{bestRoute ? bestRoute.route_name : 'No completed route data yet'}</strong>
                {bestRoute && <span>{percentage(bestRoute.on_time_delivery_rate)} on time</span>}
              </div>
            </article>
          </section>

          <section className="dashboard-chart-grid route-analysis-grid" aria-label="Route analytics">
            <RouteChart routes={visibleRoutes} loading={loading} />
            <section className="dashboard-panel route-corridor-panel">
              <header className="dashboard-panel-heading">
                <div>
                  <h2>Selected Corridor</h2>
                  <p>{selectedRoute ? selectedRoute.route_name : 'Choose a route below to inspect its corridor'}</p>
                </div>
                <MapPin size={17} aria-hidden="true" />
              </header>
              {loading ? (
                <div className="dashboard-chart-loading" role="status"><span className="spinner" /><span>Loading route details...</span></div>
              ) : (
                <RouteSchematic route={selectedRoute} />
              )}
              {selectedRoute && (
                <div className="route-selected-metrics">
                  <span><strong>{selectedRoute.shipment_count.toLocaleString()}</strong> shipments</span>
                  <span><strong>{percentage(selectedRoute.on_time_delivery_rate)}</strong> on time</span>
                  <span><strong>{decimal(selectedRoute.average_delivery_time_days, ' days')}</strong> avg delivery</span>
                </div>
              )}
            </section>
          </section>

          <section className="route-comparison-panel">
            <header className="analytics-table-heading">
              <div>
                <h2>Route Performance and Alternatives</h2>
                <p>Choose a route to inspect matching recorded corridor options.</p>
              </div>
              <label className="route-search">
                <Search size={15} />
                <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search routes" aria-label="Search routes" />
              </label>
            </header>
            {selectedRoute && (
              <div className="route-alternatives">
                <div className="route-alternatives-heading">
                  <strong>Recorded alternatives for {selectedRoute.origin} to {selectedRoute.destination}</strong>
                  <span>{alternatives.length} alternatives</span>
                </div>
                {alternatives.length === 0 ? (
                  <p>No separate routes for this origin and destination are recorded yet.</p>
                ) : (
                  <div className="route-alternative-list">
                    {[selectedRoute, ...alternatives].map((route) => (
                      <button
                        key={route.route_id}
                        type="button"
                        className={`route-alternative${route.route_id === selectedRoute.route_id ? ' selected' : ''}`}
                        onClick={() => setSelectedRouteId(route.route_id)}
                      >
                        <span>{route.route_name}</span>
                        <strong>{percentage(route.on_time_delivery_rate)}</strong>
                        <small>{route.shipment_count.toLocaleString()} shipments</small>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
            <div className="analytics-table-scroll">
              <table className="analytics-table">
                <thead>
                  <tr>
                    <th>Route</th>
                    <th>Shipments</th>
                    <th>Late / delayed</th>
                    <th>On time</th>
                    <th>Avg delivery</th>
                    <th>Avg distance</th>
                    <th>Avg cost</th>
                  </tr>
                </thead>
                <tbody>
                  {loading ? (
                    <tr><td className="analytics-empty-cell" colSpan={7}>Loading route data...</td></tr>
                  ) : visibleRoutes.length === 0 ? (
                    <tr><td className="analytics-empty-cell" colSpan={7}>No route shipment data matches these filters.</td></tr>
                  ) : visibleRoutes.map((route) => (
                    <tr key={route.route_id} className={route.route_id === selectedRoute?.route_id ? 'selected-route-row' : ''}>
                      <td>
                        <button className="route-row-select" type="button" onClick={() => setSelectedRouteId(route.route_id)}>
                          <strong>{route.route_name}</strong>
                          <span>{route.route_code}</span>
                        </button>
                      </td>
                      <td>{route.shipment_count.toLocaleString()}</td>
                      <td>{route.delayed_shipments.toLocaleString()}</td>
                      <td>{percentage(route.on_time_delivery_rate)}</td>
                      <td>{decimal(route.average_delivery_time_days, ' days')}</td>
                      <td>{decimal(route.average_distance_km, ' km')}</td>
                      <td>{decimal(route.average_delivery_cost)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <p className="route-analysis-note">
            Delivery rates use completed shipments with actual delivery dates. “Alternatives” are only shown when separate route records exist for the same origin and destination; no route performance is fabricated.
          </p>
        </>
      )}
    </div>
  )
}
