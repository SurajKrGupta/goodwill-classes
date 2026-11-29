import { useCallback, useEffect, useState } from 'react'
import { useApp } from './state.jsx'
import Header from './Header.jsx'
import Hero from './Hero.jsx'
import { Courses, Timetable, FreeCourses } from './Catalog.jsx'
import { TestZone } from './Tests.jsx'
import { Resources, Jobs } from './Resources.jsx'
import { Contact, Footer } from './Contact.jsx'
import { Modals } from './Modals.jsx'
import StudentDashboard from './StudentDashboard.jsx'
import AdminApp from './admin/AdminApp.jsx'

function Site({ tabs, setTab, go }) {
  const { site } = useApp()
  if (!site) return <p className="skeleton wrap" role="status">Loading…</p>
  return (
    <main id="top">
      <Hero go={go} />
      <Courses />
      <Timetable />
      <FreeCourses />
      <TestZone tab={tabs.tests} setTab={setTab('tests')} />
      <Resources tab={tabs.resources} setTab={setTab('resources')} />
      <Jobs />
      <Contact />
    </main>
  )
}

export default function App() {
  const { toast, path, navigate, site } = useApp()
  const [tabs, setTabs] = useState({ tests: 'quiz', resources: 'pyq' })
  const onSite = !path.startsWith('/admin') && path !== '/dashboard'

  const go = useCallback((id, group, tab) => {
    if (group) setTabs((t) => ({ ...t, [group]: tab }))
    if (window.location.pathname !== '/') navigate('/')
    // wait for the home page to render before scrolling to a section on it
    setTimeout(() => requestAnimationFrame(() => {
      const el = document.getElementById(id)
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }), 30)
  }, [navigate])
  const setTab = (group) => (tab) => setTabs((t) => ({ ...t, [group]: tab }))

  useEffect(() => { document.title = site?.brand?.name ? site.brand.name.replace(/\b(\w)(\w*)/g, (_, a, b) => a + b.toLowerCase()) : 'Goodwill Classes' }, [site])

  const banner = site?.announcement
  return (
    <>
      {banner?.enabled && banner.text && <div className="banner" role="note" data-testid="announcement">{banner.text}</div>}
      <Header go={go} />
      {path.startsWith('/admin') ? <AdminApp /> : path === '/dashboard' ? <StudentDashboard /> : <Site tabs={tabs} setTab={setTab} go={go} />}
      {onSite && site && <Footer />}
      <Modals />
      {toast && <div className="toast" role="status">{toast}</div>}
    </>
  )
}
