import { ArrowUpRight, Boxes, ShieldCheck, TrendingUp } from 'lucide-react'
import { Link } from 'react-router-dom'

const highlights = [
  { icon: Boxes, text: 'Shipment operations in one workspace' },
  { icon: TrendingUp, text: 'Data-led delivery performance' },
  { icon: ShieldCheck, text: 'Private, role-aware access' },
]

export default function AuthLayout({ children }) {
  return (
    <main className="auth-shell">
      <section className="auth-visual">
        <Link className="auth-brand" to="/login" aria-label="SmartRoute sign in">
          <span className="auth-brand-mark"><ArrowUpRight size={22} /></span>
          <span>SmartRoute</span>
        </Link>

        <div className="auth-visual-copy">
          <span className="auth-eyebrow">Logistics intelligence platform</span>
          <h1>Move every delivery forward.</h1>
          <p>
            A clearer view of your operations, routes, and delivery performance
            starts here.
          </p>
          <ul className="auth-highlights">
            {highlights.map(({ icon: Icon, text }) => (
              <li key={text}>
                <span><Icon size={17} /></span>
                {text}
              </li>
            ))}
          </ul>
        </div>

        <p className="auth-visual-footer">SmartRoute · Logistics operations workspace</p>
      </section>

      <section className="auth-form-region">
        <div className="auth-form-card">
          <div className="auth-mobile-brand">
            <span className="auth-brand-mark"><ArrowUpRight size={20} /></span>
            <span>SmartRoute</span>
          </div>
          {children}
          <p className="auth-security-note">
            <ShieldCheck size={15} />
            Your account credentials are protected.
          </p>
        </div>
      </section>
    </main>
  )
}
