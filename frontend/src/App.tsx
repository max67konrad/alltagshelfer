import { Navigate, Route, Routes } from 'react-router'
import { lazy, Suspense } from 'react'
import './App.css'
import './shell.css'
import './theme-v011.css'
import './mobile.css'
import './mobile-v014.css'
import './mobile-v0141.css'
import './mobile-v015.css'
import RequireAuth from './auth/RequireAuth'
import AppShell from './layout/AppShell'
import LoginPage from './pages/LoginPage'
import TodayPage from './pages/TodayPage'

// Preserve the complete v0.12 UI code for future restoration; never import it
// into the primary bundle and never fetch its endpoints by default.
const DailyAssistantPage = lazy(() => import('./pages/DailyAssistantPage'))
const DailyCalendarPage = lazy(() => import('./pages/DailyCalendarPage'))
const DailyTasksPage = lazy(() => import('./pages/DailyTasksPage'))
const DailyRemindersPage = lazy(() => import('./pages/DailyRemindersPage'))
const DailyNotesPage = lazy(() => import('./pages/DailyNotesPage'))
const DailyHomelabPage = lazy(() => import('./pages/DailyHomelabPage'))
const DailySettingsPage = lazy(() => import('./pages/DailySettingsPage'))

const OldHomelabSetup = lazy(() => import('./pages/HomelabPage'))

export default function App() {
  return <Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route element={<RequireAuth />}>
      <Route element={<AppShell />}>
        <Route index element={<TodayPage />} />
        <Route path="assistant" element={<Suspense fallback={<div className="ah-loading" role="status">Bereich wird geladen …</div>}><DailyAssistantPage /></Suspense>} />
        <Route path="calendar" element={<Suspense fallback={<div className="ah-loading" role="status">Bereich wird geladen …</div>}><DailyCalendarPage /></Suspense>} />
        <Route path="tasks" element={<Suspense fallback={<div className="ah-loading" role="status">Bereich wird geladen …</div>}><DailyTasksPage /></Suspense>} />
        <Route path="reminders" element={<Suspense fallback={<div className="ah-loading" role="status">Bereich wird geladen …</div>}><DailyRemindersPage /></Suspense>} />
        <Route path="notes" element={<Suspense fallback={<div className="ah-loading" role="status">Bereich wird geladen …</div>}><DailyNotesPage /></Suspense>} />
        <Route path="homelab" element={<Suspense fallback={<div className="ah-loading" role="status">Bereich wird geladen …</div>}><DailyHomelabPage /></Suspense>} />
        <Route path="homelab/setup" element={<Suspense fallback={<p className="ah-muted">Lädt ...</p>}><OldHomelabSetup /></Suspense>} />
        <Route path="settings" element={<Suspense fallback={<div className="ah-loading" role="status">Bereich wird geladen …</div>}><DailySettingsPage /></Suspense>} />
      </Route>
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes>
}
