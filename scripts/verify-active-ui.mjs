// Static guard against accidentally reviving the old dashboard or Proxmox polling.
// Run from any working directory: node scripts/verify-active-ui.mjs
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const read = path => readFileSync(resolve(root, path), 'utf8')
const assertions = []

function check(name, passed) {
  assertions.push([name, passed])
}

const app = read('frontend/src/App.tsx')
const shell = read('frontend/src/layout/AppShell.tsx')
const homelab = read('frontend/src/pages/DailyHomelabPage.tsx')
const today = read('frontend/src/pages/TodayPage.tsx')
const assistant = read('backend/app/routes/central_assistant.py')
const api = read('backend/app/main.py')

check('No old dashboard/theme CSS imported',
  !app.includes("import './App.css'") &&
  !app.includes("import './shell.css'") &&
  !app.includes("import './theme-v011.css'"))
check('Obsolete Homelab route redirects to new monitor',
  app.includes('<Navigate to="/homelab" replace />') &&
  !app.includes("import('./pages/HomelabPage')"))
check('Homelab UI does not call old Proxmox overview',
  !homelab.includes('getHomelabOverview') &&
  !homelab.includes('/homelab/setup') &&
  !homelab.includes('PROXMOX API'))
check('AI reads ProxMenux instead of direct Proxmox',
  assistant.includes('from app.services.proxmenux_context import homelab_context') &&
  !assistant.includes('from app.services.homelab import homelab_context'))
check('Direct Proxmox router opt-in only',
  api.includes('FEATURE_DIRECT_PROXMOX_ENABLED') &&
  api.includes('if DIRECT_PROXMOX_ENABLED:'))
check('Homepage skips hidden Homelab polling',
  today.includes('if (loadHomePreferences().homelab)'))
check('Desktop keyboard command palette exists',
  shell.includes('<CommandPalette') &&
  shell.includes("event.key.toLowerCase() === 'k'"))

for (const [name, passed] of assertions) {
  console.log(`${passed ? 'OK' : 'FAIL'} ${name}`)
}
if (assertions.some(([, passed]) => !passed)) process.exitCode = 1
