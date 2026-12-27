import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <main className="not-found">
      <div>
        <h1>404</h1>
        <p>The requested SmartRoute page does not exist.</p>
        <Link className="nav-link" to="/" style={{ justifyContent: 'center', color: '#2563eb' }}>
          <ArrowLeft size={16} />
          Return to overview
        </Link>
      </div>
    </main>
  )
}
