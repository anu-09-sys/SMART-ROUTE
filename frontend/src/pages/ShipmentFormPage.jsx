import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Save, Truck } from 'lucide-react'
import api from '../services/api.js'

function today() {
  const now = new Date()
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset())
  return now.toISOString().slice(0, 10)
}

function emptyShipment() {
  return {
    shipment_code: '',
    customer_name: '',
    order_date: today(),
    dispatch_date: '',
    expected_delivery_date: '',
    actual_delivery_date: '',
    origin: '',
    destination: '',
    distance_km: '',
    driver_id: '',
    warehouse_id: '',
    traffic_condition: 'unknown',
    weather_condition: 'unknown',
    warehouse_processing_hours: '0',
    transportation_cost: '0',
    delivery_status: 'pending',
  }
}

const statusOptions = [
  ['pending', 'Pending'],
  ['in_transit', 'In transit'],
  ['delivered', 'Delivered'],
  ['delayed', 'Delayed'],
  ['cancelled', 'Cancelled'],
]

export default function ShipmentFormPage() {
  const { shipmentId } = useParams()
  const navigate = useNavigate()
  const editing = Boolean(shipmentId)
  const [form, setForm] = useState(emptyShipment)
  const [options, setOptions] = useState({ drivers: [], warehouses: [] })
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [loadError, setLoadError] = useState('')
  const [loadCount, setLoadCount] = useState(0)

  useEffect(() => {
    let active = true

    async function loadForm() {
      setLoading(true)
      setLoadError('')
      try {
        const [optionsResponse, shipmentResponse] = await Promise.all([
          api.get('/api/shipments/options'),
          editing ? api.get(`/api/shipments/${shipmentId}`) : Promise.resolve(null),
        ])
        if (!active) return
        setOptions(optionsResponse.data)
        if (shipmentResponse) {
          const record = shipmentResponse.data.shipment
          setForm(Object.fromEntries(
            Object.entries(emptyShipment()).map(([key, defaultValue]) => [
              key,
              record[key] == null ? defaultValue : String(record[key]),
            ]),
          ))
        }
      } catch (requestError) {
        if (active) setLoadError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadForm()
    return () => {
      active = false
    }
  }, [editing, shipmentId, loadCount])

  function changeField(event) {
    const { name, value } = event.target
    setForm((current) => ({ ...current, [name]: value }))
  }

  async function submitForm(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    const payload = {
      ...form,
      driver_id: form.driver_id || null,
      warehouse_id: form.warehouse_id || null,
      dispatch_date: form.dispatch_date || null,
      actual_delivery_date: form.actual_delivery_date || null,
    }
    try {
      if (editing) {
        await api.put(`/api/shipments/${shipmentId}`, payload)
      } else {
        await api.post('/api/shipments', payload)
      }
      navigate('/shipments', {
        replace: true,
        state: { notice: editing ? 'Shipment updated successfully.' : 'Shipment created successfully.' },
      })
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return (
      <div className="shipment-form-loading" role="status">
        <span className="spinner" />
        <span>Loading shipment form...</span>
      </div>
    )
  }

  if (loadError) {
    return (
      <section className="shipment-error" role="alert">
        <strong>Shipment form could not be loaded.</strong>
        <span>{loadError}</span>
        <button type="button" onClick={() => setLoadCount((count) => count + 1)}>Retry</button>
      </section>
    )
  }

  return (
    <div className="shipment-form-page">
      <Link className="shipment-back-link" to="/shipments"><ArrowLeft size={16} /> Back to shipments</Link>
      <header className="shipment-page-header">
        <div>
          <span className="dashboard-eyebrow"><Truck size={14} /> Shipment records</span>
          <h1>{editing ? 'Edit shipment' : 'Add shipment'}</h1>
          <p>Enter the shipment details. Customer and route records are linked automatically.</p>
        </div>
      </header>

      {error && <div className="shipment-form-error" role="alert">{error}</div>}

      <form className="shipment-form-panel" onSubmit={submitForm}>
        <section className="shipment-form-section">
          <div className="shipment-form-section-heading">
            <h2>Shipment and customer</h2>
            <p>Identifiers and delivery schedule</p>
          </div>
          <div className="shipment-form-grid">
            <label>
              <span>Shipment ID <b>*</b></span>
              <input name="shipment_code" value={form.shipment_code} onChange={changeField} maxLength={50} required />
            </label>
            <label>
              <span>Customer name <b>*</b></span>
              <input name="customer_name" value={form.customer_name} onChange={changeField} maxLength={120} required />
            </label>
            <label>
              <span>Order date <b>*</b></span>
              <input name="order_date" type="date" value={form.order_date} onChange={changeField} required />
            </label>
            <label>
              <span>Dispatch date</span>
              <input name="dispatch_date" type="date" value={form.dispatch_date} min={form.order_date} onChange={changeField} />
            </label>
            <label>
              <span>Expected delivery date <b>*</b></span>
              <input name="expected_delivery_date" type="date" value={form.expected_delivery_date} min={form.order_date} onChange={changeField} required />
            </label>
            <label>
              <span>Actual delivery date{form.delivery_status === 'delivered' && <b> *</b>}</span>
              <input name="actual_delivery_date" type="date" value={form.actual_delivery_date} min={form.dispatch_date || form.order_date} onChange={changeField} required={form.delivery_status === 'delivered'} />
            </label>
          </div>
        </section>

        <section className="shipment-form-section">
          <div className="shipment-form-section-heading">
            <h2>Route and assignment</h2>
            <p>Route details and optional resource assignments</p>
          </div>
          <div className="shipment-form-grid">
            <label>
              <span>Origin <b>*</b></span>
              <input name="origin" value={form.origin} onChange={changeField} maxLength={100} required />
            </label>
            <label>
              <span>Destination <b>*</b></span>
              <input name="destination" value={form.destination} onChange={changeField} maxLength={100} required />
            </label>
            <label>
              <span>Distance (km) <b>*</b></span>
              <input name="distance_km" type="number" value={form.distance_km} onChange={changeField} min="0.01" max="99999999.99" step="0.01" required />
            </label>
            <label>
              <span>Driver</span>
              <select name="driver_id" value={form.driver_id} onChange={changeField}>
                <option value="">Unassigned</option>
                {options.drivers.map((driver) => (
                  <option key={driver.id} value={driver.id}>{driver.code} — {driver.name}</option>
                ))}
              </select>
            </label>
            <label>
              <span>Warehouse</span>
              <select name="warehouse_id" value={form.warehouse_id} onChange={changeField}>
                <option value="">Unassigned</option>
                {options.warehouses.map((warehouse) => (
                  <option key={warehouse.id} value={warehouse.id}>{warehouse.code} — {warehouse.name}</option>
                ))}
              </select>
            </label>
            <label>
              <span>Delivery status <b>*</b></span>
              <select name="delivery_status" value={form.delivery_status} onChange={changeField} required>
                {statusOptions.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
          </div>
        </section>

        <section className="shipment-form-section">
          <div className="shipment-form-section-heading">
            <h2>Conditions and cost</h2>
            <p>Operational context recorded for this shipment</p>
          </div>
          <div className="shipment-form-grid">
            <label>
              <span>Traffic condition</span>
              <select name="traffic_condition" value={form.traffic_condition} onChange={changeField}>
                {['unknown', 'low', 'moderate', 'heavy', 'severe'].map((value) => <option key={value} value={value}>{value[0].toUpperCase() + value.slice(1)}</option>)}
              </select>
            </label>
            <label>
              <span>Weather condition</span>
              <select name="weather_condition" value={form.weather_condition} onChange={changeField}>
                {['unknown', 'clear', 'rain', 'storm', 'fog', 'snow'].map((value) => <option key={value} value={value}>{value[0].toUpperCase() + value.slice(1)}</option>)}
              </select>
            </label>
            <label>
              <span>Warehouse processing time (hours)</span>
              <input name="warehouse_processing_hours" type="number" value={form.warehouse_processing_hours} onChange={changeField} min="0" max="999999.99" step="0.01" />
            </label>
            <label>
              <span>Transportation cost</span>
              <input name="transportation_cost" type="number" value={form.transportation_cost} onChange={changeField} min="0" max="9999999999.99" step="0.01" />
            </label>
          </div>
        </section>

        <footer className="shipment-form-actions">
          <Link className="shipment-secondary-button" to="/shipments">Cancel</Link>
          <button className="shipment-primary-button" type="submit" disabled={saving}>
            <Save size={16} /> {saving ? 'Saving...' : editing ? 'Save changes' : 'Create shipment'}
          </button>
        </footer>
      </form>
    </div>
  )
}
