import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CalendarDays, Check, Clock3, Info, MapPin, Pencil, Truck } from 'lucide-react'
import api from '../services/api.js'

function displayDate(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(`${value}T00:00:00`))
}

function Detail({ label, value }) {
  return (
    <div className="shipment-detail-item">
      <span>{label}</span>
      <strong>{value || '—'}</strong>
    </div>
  )
}

export default function ShipmentDetailsPage() {
  const { shipmentId } = useParams()
  const [shipment, setShipment] = useState(null)
  const [tracking, setTracking] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function loadShipment() {
      setLoading(true)
      setError('')
      try {
        const [shipmentResponse, trackingResponse] = await Promise.all([
          api.get(`/api/shipments/${shipmentId}`),
          api.get(`/api/shipments/${shipmentId}/tracking`),
        ])
        if (active) {
          setShipment(shipmentResponse.data.shipment)
          setTracking(trackingResponse.data.tracking)
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }
    loadShipment()
    return () => {
      active = false
    }
  }, [shipmentId])

  if (loading) {
    return <div className="shipment-form-loading" role="status"><span className="spinner" /> Loading shipment details...</div>
  }
  if (error) {
    return (
      <section className="shipment-error" role="alert">
        <strong>Shipment details could not be loaded.</strong>
        <span>{error}</span>
        <Link to="/shipments">Back to shipments</Link>
      </section>
    )
  }
  if (!shipment) return null

  const statusLabel = shipment.delivery_status.replace("_", " ")

  return (
    <div className="shipment-details-page">
      <Link className="shipment-back-link" to="/shipments"><ArrowLeft size={16} /> Back to shipments</Link>
      <header className="shipment-details-header">
        <div>
          <span className="dashboard-eyebrow"><Truck size={14} /> Shipment details</span>
          <h1>{shipment.shipment_code}</h1>
          <p>{shipment.customer_name}</p>
        </div>
        <div className="shipment-details-actions">
          <span className={`shipment-status status-${shipment.delivery_status}`}>{statusLabel}</span>
          <Link className="shipment-primary-button" to={`/shipments/${shipment.shipment_id}/edit`}>
            <Pencil size={16} /> Edit shipment
          </Link>
        </div>
      </header>

      <section className="shipment-route-card">
        <div className="shipment-route-point">
          <span><MapPin size={17} /></span>
          <div><small>Origin</small><strong>{shipment.origin}</strong></div>
        </div>
        <span className="shipment-route-connector" aria-hidden="true" />
        <div className="shipment-route-distance">{Number(shipment.distance_km).toLocaleString()} km</div>
        <span className="shipment-route-connector" aria-hidden="true" />
        <div className="shipment-route-point destination">
          <span><MapPin size={17} /></span>
          <div><small>Destination</small><strong>{shipment.destination}</strong></div>
        </div>
      </section>

      {tracking && (
        <section className="shipment-tracking-card">
          <header className="shipment-tracking-heading">
            <div>
              <span className="dashboard-eyebrow"><Clock3 size={14} /> Shipment progress</span>
              <h2>{tracking.current_stage}</h2>
            </div>
            <strong className="shipment-tracking-percent">{tracking.progress_percent}%</strong>
          </header>
          <div
            className="shipment-tracking-progress"
            role="progressbar"
            aria-label="Estimated shipment progress"
            aria-valuemin="0"
            aria-valuemax="100"
            aria-valuenow={tracking.progress_percent}
          >
            <span style={{ width: `${tracking.progress_percent}%` }} />
          </div>
          <div className="shipment-tracking-location">
            <MapPin size={16} />
            <div>
              <small>Status-derived position (simulated)</small>
              <strong>{tracking.current_location}</strong>
            </div>
          </div>
          <ol className="shipment-tracking-milestones">
            {tracking.milestones.map((milestone) => (
              <li className={`tracking-milestone ${milestone.state}`} key={milestone.label}>
                <span className="tracking-milestone-icon">
                  {milestone.state === 'completed' ? <Check size={14} /> : <span />}
                </span>
                <div>
                  <strong>{milestone.label}</strong>
                  <small>
                    {milestone.date
                      ? displayDate(milestone.date)
                      : milestone.state === 'current'
                        ? 'Current stage'
                        : milestone.state === 'cancelled'
                          ? 'Not reached'
                          : 'Not recorded'}
                  </small>
                </div>
              </li>
            ))}
          </ol>
          <p className="shipment-tracking-disclaimer"><Info size={15} />{tracking.simulation_note}</p>
        </section>
      )}

      <div className="shipment-detail-grid">
        <section className="shipment-detail-card">
          <header><CalendarDays size={17} /><h2>Delivery schedule</h2></header>
          <div className="shipment-detail-list">
            <Detail label="Order date" value={displayDate(shipment.order_date)} />
            <Detail label="Dispatch date" value={displayDate(shipment.dispatch_date)} />
            <Detail label="Expected delivery" value={displayDate(shipment.expected_delivery_date)} />
            <Detail label="Actual delivery" value={displayDate(shipment.actual_delivery_date)} />
          </div>
        </section>
        <section className="shipment-detail-card">
          <header><Truck size={17} /><h2>Operations</h2></header>
          <div className="shipment-detail-list">
            <Detail label="Driver" value={shipment.driver_name ? `${shipment.driver_code} — ${shipment.driver_name}` : 'Unassigned'} />
            <Detail label="Warehouse" value={shipment.warehouse_name || 'Unassigned'} />
            <Detail label="Traffic" value={shipment.traffic_condition} />
            <Detail label="Weather" value={shipment.weather_condition} />
            <Detail label="Warehouse processing" value={`${shipment.warehouse_processing_hours} hours`} />
            <Detail label="Transportation cost" value={Number(shipment.transportation_cost).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} />
          </div>
        </section>
      </div>
    </div>
  )
}
