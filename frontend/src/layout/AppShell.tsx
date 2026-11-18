import { useCallback, useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate, useSearchParams } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import CommandPalette from '../components/CommandPalette'
import BrandMark from '../ui/BrandMark'
import { APP_VERSION } from '../version'
import QuickCapture from '../components/QuickCapture'
import type { CaptureMode } from '../components/QuickCapture'
import Icon from '../ui/Icon'
import type { IconName } from '../ui/Icon'

const tabs: { to: string; label: string; icon: IconName; end?: boolean }[] = [
  { to: '/', label: 'Heute', icon: 'dashboard', end: true },
  { to: '/assistant', label: 'Assistent', icon: 'sparkle' },
  { to: '/calendar', label: 'Kalender', icon: 'calendar' },
  { to: '/tasks', label: 'Aufgaben', icon: 'tasks' },
  { to: '/homelab', label: 'Homelab', icon: 'homelab' },
  { to: '/news', label: 'News', icon: 'news' },
]
const extras: { to: string; label: string; icon: IconName; end?: boolean }[] = [
  { to: '/reminders', label: 'Erinnerungen', icon: 'reminders' },
  { to: '/notes', label: 'Notizen', icon: 'notes' },
  { to: '/settings', label: 'Einstellungen', icon: 'settings' },
]

export default function AppShell() {
  const { user, logoutUser } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [params, setParams] = useSearchParams()
  const [message, setMessage] = useState('')
  const [online, setOnline] = useState(navigator.onLine)
  const [commandOpen, setCommandOpen] = useState(false)
  const [dockCompact, setDockCompact] = useState(false)
  const [captureText, setCaptureText] = useState('')
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try { return localStorage.getItem('alltagshelfer.sidebar-collapsed.v1') === 'true' }
    catch { return false }
  })
  const closeCommand = useCallback(() => setCommandOpen(false), [])
  const currentPage = [...tabs, ...extras].find(item => item.to === location.pathname)?.label || 'Heute'
  const activeTabIndex = tabs.findIndex(item => item.to === location.pathname)
  const captureParam = params.get('capture')
  const captureMode: CaptureMode | null = captureParam === 'task' || captureParam === 'reminder' || captureParam === 'note' ? captureParam : null

  useEffect(() => {
    const update = () => setOnline(navigator.onLine)
    window.addEventListener('online', update)
    window.addEventListener('offline', update)
    return () => { window.removeEventListener('online', update); window.removeEventListener('offline', update) }
  }, [])
  useEffect(() => {
    if (!message) return
    const timeout = window.setTimeout(() => setMessage(''), 5000)
    return () => window.clearTimeout(timeout)
  }, [message])
  useEffect(() => {
    try { localStorage.setItem('alltagshelfer.sidebar-collapsed.v1', String(sidebarCollapsed)) }
    catch { /* Private browsing may block local storage. */ }
  }, [sidebarCollapsed])
  useEffect(() => {
    function handleShortcut(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setCommandOpen(true)
      }
    }
    window.addEventListener('keydown', handleShortcut)
    return () => window.removeEventListener('keydown', handleShortcut)
  }, [])
  // iOS-style toolbar: reduce visual weight while scrolling down; expand on return.
  // Passive listener, a small movement threshold and one state change per direction.
  // No scroll animation, timers, network traffic or motion sensors.
  useEffect(() => {
    let previousY = window.scrollY
    const handleScroll = () => {
      const currentY = window.scrollY
      const delta = currentY - previousY
      previousY = currentY
      if (currentY < 60) {
        setDockCompact(false)
      } else if (Math.abs(delta) > 9) {
        setDockCompact(delta > 0)
      }
    }
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])
  useEffect(() => { setDockCompact(false) }, [location.pathname])
  const closeCapture = useCallback(() => setParams(current => {
    const next = new URLSearchParams(current)
    next.delete('capture')
    return next
  }, { replace: true }), [setParams])
  function openCapture(mode: CaptureMode = 'task') {
    setCaptureText('')
    setParams(current => {
      const next = new URLSearchParams(current)
      next.set('capture', mode)
      return next
    })
  }
  function captureSentence(text: string) {
    setCaptureText(text)
    setParams(current => {
      const next = new URLSearchParams(current)
      next.set('capture', 'task')
      return next
    })
  }
  async function logout() { await logoutUser(); navigate('/login', { replace: true }) }
  return <div className={`ah-shell${sidebarCollapsed ? " ah-shell-collapsed" : ""}`}>
    <aside className="ah-sidebar">
      <NavLink to="/" className="ah-brand" aria-label="Alltagshelfer Startseite">
        <span className="ah-brand-icon"><BrandMark size={40} /></span>
        <span className="ah-brand-text"><b>alltagshelfer</b><small>DEIN PERSÖNLICHER ASSISTENT</small></span>
      </NavLink>
      <span className="ah-nav-label">MENÜ</span>
      <nav className="ah-sidenav" aria-label="Hauptnavigation">
        {[...tabs, ...extras].map(item => <NavLink key={item.to} to={item.to} end={item.end} title={item.label} className={({ isActive }) => `ah-navitem${isActive ? ' is-active' : ''}`}>
          <Icon name={item.icon} size={19} /><span>{item.label}</span>
        </NavLink>)}
      </nav>
      <button type="button" className="ah-primary-action ah-sidebar-capture" onClick={() => openCapture('task')}><Icon name="plus" size={18}/> Schnell erfassen</button>
      <div className="ah-sidebar-footer">
        <span className="ah-avatar">{user?.username?.charAt(0).toUpperCase() || 'A'}</span>
        <div className="ah-sidebar-identity"><b>{user?.username}</b><small>Dein Homelab · v{APP_VERSION}</small></div>
        <button type="button" onClick={() => void logout()} className="ah-icon-btn" aria-label="Abmelden"><Icon name="logout" size={18} /></button>
      </div>
    </aside>
    <div className="ah-workspace">
      <header className="ah-header">
        <div className="ah-header-left">
          <button type="button" className="ah-icon-btn ah-sidebar-toggle"
            title={sidebarCollapsed ? 'Seitenleiste ausklappen' : 'Seitenleiste einklappen'}
            aria-label={sidebarCollapsed ? 'Seitenleiste ausklappen' : 'Seitenleiste einklappen'}
            aria-expanded={!sidebarCollapsed}
            onClick={() => setSidebarCollapsed(value => !value)}>
            <Icon name="dashboard" size={19}/>
          </button>
          <div className="ah-breadcrumb">Alltagshelfer <span>/</span><b>{currentPage}</b></div>
          <button type="button" className="ah-command-trigger" onClick={() => setCommandOpen(true)}
            aria-keyshortcuts="Control+K Meta+K" title="Schnellzugriff (Strg+K)">
            <Icon name="search" size={18}/><span>Seite oder Aktion suchen</span><kbd>Strg K</kbd>
          </button>
        </div>
        <NavLink to="/" className="ah-header-logo"><span className="ah-brand-icon"><BrandMark size={32} /></span><b>alltagshelfer</b></NavLink>
        <div className="ah-header-right">
          <span className="ah-privacy"><span className="ah-online-dot" /> Privat & selbstgehostet</span>
          <button type="button" className="ah-header-add" onClick={() => openCapture('task')} aria-label="Schnellerfassung öffnen"><Icon name="plus" size={21} /></button>
          <NavLink to="/settings" className="ah-icon-btn" aria-label="Einstellungen"><Icon name="settings" size={20}/></NavLink>
        </div>
      </header>
      {!online && <div className="ah-connectivity" role="status"><Icon name="activity" size={17}/> Keine Netzwerkverbindung. Bei Zugriff von unterwegs WireGuard prüfen.</div>}
      {message && <div className="ah-toast" role="status"><Icon name="shield" size={17}/>{message}</div>}
      <main className="ah-main"><Outlet /></main>
      <nav className={`ah-bottom-tabs ah-liquid-dock${dockCompact ? ' ah-dock-compact' : ''}`} aria-label="Schnellnavigation">
        {activeTabIndex >= 0 && <span className="ah-dock-lens" aria-hidden="true" style={{ transform: `translateX(${activeTabIndex * 100}%)` }} />}
        {tabs.map(item => <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => `ah-tab${isActive ? ' is-active' : ''}`}><Icon name={item.icon} size={21}/><span>{item.label}</span></NavLink>)}
      </nav>
    </div>
    {captureMode && <QuickCapture initialMode={captureMode} initialText={captureText} onClose={closeCapture} onCreated={msg => { closeCapture(); setMessage(msg) }}/>}
    {commandOpen && <CommandPalette onClose={closeCommand} onCapture={openCapture} onCaptureText={captureSentence} />}
  </div>
}
