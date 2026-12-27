import { Clock3, LockKeyhole } from 'lucide-react'
import { useLocation } from 'react-router-dom'

const modules = {
  '/shipments': {
    title: 'Shipment Management',
    description: 'Create, search, update, and track shipment records.',
    stage: 7,
  },
  '/analytics': {
    title: 'Logistics Analytics',
    description: 'Explore shipment performance and logistics insights.',
    stage: 9,
  },
}

export default function ModuleStatus() {
  const { pathname } = useLocation()
  const module = modules[pathname]

  if (!module) {
    return null
  }

  return (
    <>
      <header className="page-header">
        <div>
          <h1>{module.title}</h1>
          <p>{module.description}</p>
        </div>
      </header>

      <section className="module-status-card" aria-live="polite">
        <span className="module-status-icon"><LockKeyhole size={23} /></span>
        <span className="module-status-badge"><Clock3 size={14} /> Planned</span>
        <h2>This module is not available yet</h2>
        <p>
          SmartRoute is being built one stage at a time. This feature is scheduled
          for Stage {module.stage}; it is not connected or functional in the current stage.
        </p>
      </section>
    </>
  )
}
