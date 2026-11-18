import { Navigate, Route, Routes } from 'react-router'
import { lazy, Suspense } from 'react'
import './mobile.css'
import './mobile-v014.css'
import './mobile-v0141.css'
import './mobile-v015.css'
import './auth-v016.css'
import './desktop-v016.css'
import './visual-v0161.css'
import './calendar-v017.css'
import './morning-v017.css'
import './morning-v018.css'
import './news-v019.css'
import './ai-v020.css'
import './quick-capture-v021.css'
// The previous experimental glass stylesheet is retained in git but not loaded.
import './liquid-system-v0221.css'
import './performance-v023.css'
import './smart-header-v0231.css'
import './voice-v024.css'
import './capture-scroll-v0241.css'
import RequireAuth from './auth/RequireAuth'
import AppShell from './layout/AppShell'
import LoginPage from './pages/LoginPage'
import TodayPage from './pages/TodayPage'
import LiquidBackdrop from './ui/liquid/LiquidBackdrop'
import LiquidFilters from './ui/liquid/LiquidFilters'

// Preserve the complete v0.12 UI code for future restoration; never import it
// into the primary bundle and never fetch its endpoints by default.
const DailyAssistantPage = lazy(() => import('./pages/DailyAssistantPage'))
const DailyCalendarPage = lazy(() => import('./pages/DailyCalendarPage'))
const DailyTasksPage = lazy(() => import('./pages/DailyTasksPage'))
const DailyRemindersPage = lazy(() => import('./pages/DailyRemindersPage'))
const DailyNotesPage = lazy(() => import('./pages/DailyNotesPage'))
const DailyHomelabPage = lazy(() => import('./pages/DailyHomelabPage'))
const DailySettingsPage = lazy(() => import('./pages/DailySettingsPage'))
const DailyNewsPage = lazy(() => import('./pages/DailyNewsPage'))

export default function App() {
  return <div className="ah-liquid-app"><LiquidBackdrop/><LiquidFilters/><Routes>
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
        <Route path="homelab/setup" element={<Navigate to="/homelab" replace />} />
        <Route path="news" element={<Suspense fallback={<div className="ah-loading" role="status">Nachrichten werden geladen …</div>}><DailyNewsPage /></Suspense>} />
        <Route path="settings" element={<Suspense fallback={<div className="ah-loading" role="status">Bereich wird geladen …</div>}><DailySettingsPage /></Suspense>} />
      </Route>
    </Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></div>
}
