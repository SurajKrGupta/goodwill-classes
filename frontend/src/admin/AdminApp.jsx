import { useApp } from '../state.jsx'
import { BatchesPage, DashboardPage, EnrollmentsPage, JobsPage, MessagesPage, QuestionsPage, ResourcesPage, SitePage, TimetablePage, UsersPage } from './pages.jsx'

const PAGES = [
  ['/admin', 'Dashboard', DashboardPage],
  ['/admin/site', 'Website content', SitePage],
  ['/admin/batches', 'Batches', BatchesPage],
  ['/admin/timetable', 'Timetable', TimetablePage],
  ['/admin/resources', 'Study material', ResourcesPage],
  ['/admin/jobs', 'Job alerts', JobsPage],
  ['/admin/questions', 'Quiz questions', QuestionsPage],
  ['/admin/messages', 'Messages', MessagesPage],
  ['/admin/students', 'Students & admins', UsersPage],
  ['/admin/enrollments', 'Enrolments', EnrollmentsPage],
]

export default function AdminApp() {
  const { user, ready, path, navigate, setModal } = useApp()
  if (!ready) return <p className="skeleton wrap" role="status">Loading…</p>
  if (!user) {
    return (
      <main className="wrap gate">
        <h1>Admin panel</h1>
        <p>Sign in with an admin account to manage the website.</p>
        <button className="btn" type="button" onClick={() => setModal({ type: 'auth', mode: 'signin' })}>Sign in</button>
      </main>
    )
  }
  if (user.role !== 'admin') {
    return (
      <main className="wrap gate" data-testid="admin-denied">
        <h1>Admin access only</h1>
        <p>Your account is a student account, so it cannot open the admin panel.</p>
        <a className="btn" href="/" onClick={(e) => { e.preventDefault(); navigate('/') }}>Back to the site</a>
      </main>
    )
  }
  const clean = path.replace(/\/+$/, '') || '/admin'
  const page = PAGES.find(([p]) => p === clean) || PAGES[0]
  const Page = page[2]
  return (
    <div className="adm wrap" id="top">
      <nav className="adm-nav" aria-label="Admin sections">
        {PAGES.map(([p, label]) => (
          <a key={p} href={p} aria-current={p === page[0] ? 'page' : undefined} onClick={(e) => { e.preventDefault(); navigate(p) }}>{label}</a>
        ))}
      </nav>
      <main className="adm-main">
        <h1>{page[1]}</h1>
        <Page />
      </main>
    </div>
  )
}
