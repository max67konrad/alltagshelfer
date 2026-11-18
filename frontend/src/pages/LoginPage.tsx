import { useState } from 'react'
import type { FormEvent } from 'react'
import {
  Navigate,
  useLocation,
} from 'react-router'

import { useAuth } from '../auth/AuthContext'
import Icon from '../ui/Icon'
import RobotMark from '../ui/RobotMark'

export default function LoginPage() {
  const { user, loading, loginUser } = useAuth()
  const location = useLocation()
  const [username, setUsername] = useState('max')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loggingIn, setLoggingIn] = useState(false)

  const from = (location.state as { from?: string } | null)?.from ?? '/'

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (loggingIn) return

    setLoggingIn(true)
    setError(null)

    try {
      await loginUser(username.trim(), password)
    } catch {
      setError('Benutzername oder Passwort ist falsch.')
    } finally {
      setLoggingIn(false)
    }
  }

  if (loading) {
    return (
      <div className="auth-screen auth-screen-v011">
        <div className="auth-card auth-card-v011 auth-loading-card">
          <RobotMark />
          <strong>Session wird geprüft ...</strong>
        </div>
      </div>
    )
  }

  if (user) {
    return <Navigate to={from} replace />
  }

  return (
    <div className="auth-screen auth-screen-v011">
      <div className="auth-ambient" aria-hidden="true"><i /><i /><i /></div>
      <form className="auth-card auth-card-v011" onSubmit={handleSubmit}>
        <div className="auth-brand-lockup">
          <RobotMark />
          <div>
            <span className="eyebrow neon-eyebrow">ALLTAGSHELFER</span>
            <h1>Willkommen zurück.</h1>
            <p>Dein Tag. Deine Aufgaben. Dein Homelab.</p>
          </div>
        </div>

        {error && <div className="auth-error">{error}</div>}

        <label>
          <span>Benutzername</span>
          <div className="auth-input-wrap">
            <Icon name="user" size={16} />
            <input
              type="text"
              autoComplete="username"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
          </div>
        </label>

        <label>
          <span>Passwort</span>
          <div className="auth-input-wrap">
            <Icon name="settings" size={16} />
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
        </label>

        <button className="primary auth-submit" disabled={loggingIn || !username.trim() || !password}>
          <Icon name="sparkle" size={17} />
          {loggingIn ? 'Anmeldung ...' : 'Alltagshelfer öffnen'}
        </button>

        <div className="auth-status-line">
          <span><i /> Selbstgehostet</span>
          <span>Dein persönlicher Alltagshelfer</span>
        </div>
      </form>
    </div>
  )
}
