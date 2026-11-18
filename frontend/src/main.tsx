import {
  StrictMode,
} from 'react'

import {
  createRoot,
} from 'react-dom/client'

import {
  BrowserRouter,
} from 'react-router'

import './index.css'

import App from './App'
import { initializeAppearance } from './appearance'

import {
  AuthProvider,
} from './auth/AuthContext'


// Apply the persisted theme before the first React paint.
initializeAppearance()

createRoot(
  document.getElementById('root')!
).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)

// Service worker stays on the same origin; it never caches authenticated API data.
if ('serviceWorker' in navigator && window.isSecureContext) {
  window.addEventListener('load', () => { void navigator.serviceWorker.register('/sw.js').catch(() => {}) })
}
