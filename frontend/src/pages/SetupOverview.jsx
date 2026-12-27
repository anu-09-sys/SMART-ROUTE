import { Database, Server, Workflow } from 'lucide-react'
import api from '../services/api.js'
import { useApi } from '../hooks/useApi.js'
import ErrorState from '../components/ErrorState.jsx'

export default function SetupOverview() {
  const { data, loading, error, execute } = useApi(
    () => api.get('/api/health', {
      validateStatus: (status) => status < 500 || status === 503,
    }),
  )

  return (
    <>
      <header className="page-header">
        <div>
          <h1>Development Overview</h1>
          <p>Frontend foundation and service connectivity status</p>
        </div>
      </header>

      <section className="status-grid" aria-label="Setup status">
        <article className="status-card">
          <div className="status-card-header">
            <span>Frontend</span>
            <span className="status-icon"><Workflow size={18} /></span>
          </div>
          <strong>React + Vite</strong>
          <p>Application shell configured</p>
        </article>
        <article className="status-card">
          <div className="status-card-header">
            <span>Backend</span>
            <span className="status-icon"><Server size={18} /></span>
          </div>
          <strong>Flask API</strong>
          <p>REST service available on port 5000</p>
        </article>
        <article className="status-card">
          <div className="status-card-header">
            <span>Database</span>
            <span className="status-icon"><Database size={18} /></span>
          </div>
          <strong>MySQL</strong>
          <p>Configuration prepared for Stage 4</p>
        </article>
      </section>

      <section className="panel-card">
        <div className="panel-heading">
          <h2>Service connection</h2>
        </div>
        {loading ? (
          <div className="connection-row" role="status">
            <div className="spinner" style={{ width: 28, height: 28 }} />
            <div>
              <strong>Checking SmartRoute API</strong>
              <span>Requesting the health endpoint...</span>
            </div>
          </div>
        ) : error ? (
          <ErrorState message={error.message} onRetry={execute} />
        ) : (
          <div className="connection-row">
            <span className={`connection-dot${data?.database?.status === 'connected' ? ' live' : ' error'}`} />
            <div>
              <strong>
                {data?.database?.status === 'connected'
                  ? 'API and MySQL are connected'
                  : 'API responds, but MySQL is unavailable'}
              </strong>
              <span>{data?.database?.message || 'Database connectivity could not be verified.'}</span>
            </div>
          </div>
        )}
      </section>
    </>
  )
}
