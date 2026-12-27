import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import Sidebar from '../components/Sidebar.jsx'
import Topbar from '../components/Topbar.jsx'

export default function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false)

  return (
    <div className="app-shell">
      <Sidebar open={sidebarOpen} />
      <main className="main-region">
        <Topbar onMenu={() => setSidebarOpen((open) => !open)} />
        <div className="page-content">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
