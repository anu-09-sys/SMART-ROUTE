import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Info,
  LoaderCircle,
  MapPin,
  Truck,
} from 'lucide-react'
import api from '../services/api.js'

const trafficOptions = ['low', 'moderate', 'heavy', 'severe', 'unknown']
const weatherOptions = ['clear', 'rain', 'storm', 'fog', 'snow', 'unknown']

function localDate(date = new Date()) {
  const adjusted = new Date(date)
  adjusted.setMinutes(adjusted.getMinutes() - adjusted.getTimezoneOffset())
  return adjusted.toISOString().slice(0, 10)
}

function nextDate(value, days = 1) {
  if (!value) return ''
  const date = new Date(`${value}T00:00:00`)
  if (Number.isNaN(date.getTime())) return ''
  date.setDate(date.getDate() + days)
  return localDate(date)
}

function initialForm() {
  const orderDate = localDate()
  return {
    origin: '',
    destination: '',
    order_date: orderDate,
    expected_delivery_date: nextDate(orderDate, 4),
    distance_km: '',
    warehouse_processing_hours: '0',
    traffic_condition: 'unknown',
    weather_condition: 'unknown',
  }
}

function titleCase(value) {
  return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

function Metric({ label, value }) {
  return (
    <div className="prediction-training-metric">
      <span>{label}</span>
      <strong>{Number(value || 0).toLocaleString()}</strong>
    </div>
  )
}

export default function PredictionPage() {
  const [form, setForm] = useState(initialForm)
  const [locations, setLocations] = useState([])
  const [readiness, setReadiness] = useState(null)
  const [prediction, setPrediction] = useState(null)
  const [loading, setLoading] = useState(true)
  const [predicting, setPredicting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    async function loadPredictionStatus() {
      setLoading(true)
      setError('')
      try {
        const [statusResponse, optionsResponse] = await Promise.all([
          api.get('/api/predictions/status'),
          api.get('/api/shipments/options'),
        ])
        if (active) {
          setReadiness(statusResponse.data)
          setLocations(optionsResponse.data.locations)
        }
      } catch (requestError) {
        if (active) setError(requestError.message)
      } finally {
        if (active) setLoading(false)
      }
    }

    loadPredictionStatus()
    return () => {
      active = false
    }
  }, [])

  function changeField(event) {
    const { name, value } = event.target
    setForm((current) => ({ ...current, [name]: value }))
    setPrediction(null)
  }

  async function submitPrediction(event) {
    event.preventDefault()
    setPredicting(true)
    setError('')
    setPrediction(null)
    try {
      const response = await api.post('/api/predictions/delay', {
        ...form,
        distance_km: Number(form.distance_km),
        warehouse_processing_hours: Number(form.warehouse_processing_hours),
      })
      setPrediction(response.data.prediction)
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setPredicting(false)
    }
  }

  const riskTone = prediction?.risk_level.toLowerCase()

  return (
    <div className="prediction-page">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-eyebrow"><Activity size={14} /> Predictive analysis</span>
          <h1>Delivery Delay Prediction</h1>
          <p>Estimate delay risk and delivery time from saved shipment history.</p>
        </div>
      </header>

      <section className={`prediction-readiness${readiness?.ready ? ' ready' : ''}`} aria-live="polite">
        <span className="prediction-readiness-icon">
          {loading
            ? <LoaderCircle size={19} className="refresh-spinning" />
            : readiness?.ready
              ? <CheckCircle2 size={19} />
              : <AlertTriangle size={19} />}
        </span>
        <div className="prediction-readiness-copy">
          <strong>{loading ? 'Checking training data...' : readiness?.ready ? 'Model ready' : 'More historical data needed'}</strong>
          <p>{loading ? 'Loading saved delivery outcomes.' : readiness?.message || 'Prediction readiness is unavailable.'}</p>
        </div>
        {readiness && (
          <div className="prediction-training-counts">
            <Metric label="On time" value={readiness.on_time_shipments} />
            <Metric label="Delayed" value={readiness.delayed_shipments} />
            <Metric label="Completed" value={readiness.completed_shipments} />
          </div>
        )}
      </section>

      {error && (
        <div className="dashboard-error prediction-error" role="alert">
          <AlertTriangle size={20} />
          <div>
            <strong>Prediction request failed</strong>
            <p>{error}</p>
          </div>
        </div>
      )}

      <div className="prediction-layout">
        <form className="prediction-form-panel" onSubmit={submitPrediction}>
          <header className="prediction-panel-heading">
            <div>
              <span><Truck size={15} /> Shipment conditions</span>
              <h2>Enter delivery details</h2>
            </div>
          </header>
          <p className="prediction-form-hint">
            Predictions use the saved delay and on-time outcomes shown above. The form does not create a shipment.
          </p>

          <datalist id="prediction-locations">
            {locations.map((item) => <option key={item} value={item} />)}
          </datalist>

          <div className="prediction-form-grid">
            <label>
              <span><MapPin size={14} /> Origin</span>
              <input name="origin" value={form.origin} onChange={changeField} list="prediction-locations" maxLength={100} required />
            </label>
            <label>
              <span><MapPin size={14} /> Destination</span>
              <input name="destination" value={form.destination} onChange={changeField} list="prediction-locations" maxLength={100} required />
            </label>
            <label>
              <span><CalendarDays size={14} /> Order date</span>
              <input name="order_date" type="date" value={form.order_date} onChange={changeField} required />
            </label>
            <label>
              <span><CalendarDays size={14} /> Expected delivery</span>
              <input
                name="expected_delivery_date"
                type="date"
                value={form.expected_delivery_date}
                min={nextDate(form.order_date)}
                onChange={changeField}
                required
              />
            </label>
            <label>
              <span>Distance (km)</span>
              <input
                name="distance_km"
                type="number"
                min="0.01"
                max="99999999.99"
                step="0.01"
                value={form.distance_km}
                onChange={changeField}
                required
              />
            </label>
            <label>
              <span>Warehouse processing (hours)</span>
              <input
                name="warehouse_processing_hours"
                type="number"
                min="0"
                max="10000"
                step="0.1"
                value={form.warehouse_processing_hours}
                onChange={changeField}
                required
              />
            </label>
            <label>
              <span>Traffic condition</span>
              <select name="traffic_condition" value={form.traffic_condition} onChange={changeField}>
                {trafficOptions.map((option) => <option key={option} value={option}>{titleCase(option)}</option>)}
              </select>
            </label>
            <label>
              <span>Weather condition</span>
              <select name="weather_condition" value={form.weather_condition} onChange={changeField}>
                {weatherOptions.map((option) => <option key={option} value={option}>{titleCase(option)}</option>)}
              </select>
            </label>
          </div>
          <button
            className="prediction-submit"
            type="submit"
            disabled={loading || predicting || !readiness?.ready}
          >
            {predicting ? <LoaderCircle size={16} className="refresh-spinning" /> : <Activity size={16} />}
            {predicting ? 'Training and predicting...' : 'Predict delivery risk'}
          </button>
        </form>

        <section className="prediction-result-panel" aria-live="polite">
          {prediction ? (
            <>
              <header className="prediction-panel-heading">
                <div>
                  <span><Activity size={15} /> Model result</span>
                  <h2>Predicted delivery outcome</h2>
                </div>
                <span className={`prediction-risk-badge ${riskTone}`}>{prediction.risk_level} risk</span>
              </header>

              <div className="prediction-result-grid">
                <article>
                  <small>Delay probability</small>
                  <strong>{prediction.delayed_probability.toFixed(1)}%</strong>
                  <span>{prediction.predicted_to_be_delayed ? 'Model predicts a delay' : 'Model predicts on-time delivery'}</span>
                </article>
                <article>
                  <small>Estimated delivery</small>
                  <strong>{prediction.estimated_delivery_days.toFixed(1)} days</strong>
                  <span>{new Date(`${prediction.estimated_delivery_date}T00:00:00`).toLocaleDateString()}</span>
                </article>
              </div>

              <div className="prediction-factors">
                <h3>Factors used by the model</h3>
                <p>Relative model importance; these factors do not prove causation.</p>
                {prediction.feature_importance.map((item) => (
                  <div className="prediction-factor" key={item.factor}>
                    <div><span>{item.factor}</span><strong>{(item.importance * 100).toFixed(1)}%</strong></div>
                    <span
                      className="prediction-factor-track"
                      role="meter"
                      aria-label={`${item.factor} importance`}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-valuenow={Number((item.importance * 100).toFixed(1))}
                    >
                      <span style={{ width: `${item.importance * 100}%` }} />
                    </span>
                  </div>
                ))}
              </div>

              <footer className="prediction-validation">
                <span><Info size={14} /> Holdout validation · {prediction.training.validation_shipments} shipments</span>
                <div>
                  <span>Accuracy <strong>{(prediction.training.accuracy * 100).toFixed(1)}%</strong></span>
                  <span>Recall <strong>{(prediction.training.recall * 100).toFixed(1)}%</strong></span>
                  <span>F1 <strong>{(prediction.training.f1_score * 100).toFixed(1)}%</strong></span>
                </div>
              </footer>
            </>
          ) : (
            <div className="prediction-result-empty">
              <span><Clock3 size={22} /></span>
              <h2>{readiness?.ready ? 'Ready to estimate' : 'Prediction unavailable yet'}</h2>
              <p>
                {readiness?.ready
                  ? 'Enter a route and its operating conditions to see a model-based estimate.'
                  : 'Add enough real completed and delayed shipment records to train a reliable model.'}
              </p>
            </div>
          )}
        </section>
      </div>

      <p className="prediction-disclaimer">
        Estimates are generated from historical shipment data, not guarantees. Risk categories are Low (&lt;33%), Medium (33–65.9%), and High (66% or above).
      </p>
    </div>
  )
}
