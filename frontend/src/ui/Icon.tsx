import type { SVGProps } from 'react'

export type IconName =
  | 'dashboard'
  | 'assistant'
  | 'idea'
  | 'inbox'
  | 'star'
  | 'archive'
  | 'projects'
  | 'calendar'
  | 'tasks'
  | 'notes'
  | 'reminders'
  | 'memory'
  | 'knowledge'
  | 'news'
  | 'business'
  | 'search'
  | 'settings'
  | 'logout'
  | 'globe'
  | 'sparkle'
  | 'clock'
  | 'sunrise'
  | 'target'
  | 'chart'
  | 'send'
  | 'trash'
  | 'user'
  | 'activity'
  | 'homelab'
  | 'server'
  | 'container'
  | 'storage'
  | 'shield'
  | 'plus'
  | 'microphone'
  | 'square'
  | 'file-audio'
  | 'volume-2'

interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'name'> {
  name: IconName
  size?: number
}

function paths(name: IconName) {
  switch (name) {
    case 'microphone':
      return <><rect x="9" y="3" width="6" height="12" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3M8 21h8" /></>
    case 'square':
      return <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" stroke="none" />
    case 'file-audio':
      return <><path d="M5 3h10l4 4v14H5zM15 3v5h4"/><path d="M9 12v5a2 2 0 1 0 2 2v-5l4-1" /></>
    case 'volume-2':
      return <><path d="M4 9v6h4l5 4V5L8 9H4"/><path d="M16 9a4 4 0 0 1 0 6M19 6a8 8 0 0 1 0 12"/></>
    case 'plus':
      return <path d="M12 5v14M5 12h14" />
    case 'dashboard':
      return <><rect x="3" y="3" width="7" height="7" rx="2" /><rect x="14" y="3" width="7" height="7" rx="2" /><rect x="3" y="14" width="7" height="7" rx="2" /><rect x="14" y="14" width="7" height="7" rx="2" /></>
    case 'assistant':
      return <><rect x="4" y="7" width="16" height="12" rx="4" /><path d="M12 4v3" /><path d="M9 4h6" /><circle cx="9" cy="13" r="1" fill="currentColor" stroke="none" /><circle cx="15" cy="13" r="1" fill="currentColor" stroke="none" /><path d="M9.5 16h5" /></>
    case 'idea':
      return <><path d="M9 18h6" /><path d="M10 22h4" /><path d="M8.5 14.5C6.9 13.4 6 11.6 6 9.5a6 6 0 1 1 12 0c0 2.1-.9 3.9-2.5 5-1 .7-1.5 1.5-1.5 2.5h-4c0-1-.5-1.8-1.5-2.5Z" /></>
    case 'inbox':
      return <><path d="M4 5h16v14H4z" /><path d="m4 7 8 6 8-6" /></>
    case 'star':
      return <path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1L3.2 9.4l6.1-.9L12 3Z" />
    case 'archive':
      return <><path d="M4 7h16v13H4z" /><path d="M3 4h18v4H3z" /><path d="M9 12h6" /></>
    case 'projects':
      return <><path d="M4 7h16v13H4z" /><path d="M9 7V5h6v2" /><path d="M4 12h16" /><path d="M10 12v2h4v-2" /></>
    case 'calendar':
      return <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M8 3v4M16 3v4M3 10h18" /><path d="M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01" /></>
    case 'tasks':
      return <><rect x="4" y="4" width="16" height="16" rx="3" /><path d="m8 12 2.2 2.2L16 8.5" /></>
    case 'notes':
      return <><path d="M5 3h10l4 4v14H5z" /><path d="M15 3v5h5" /><path d="M8 12h8M8 16h6" /></>
    case 'reminders':
      return <><path d="M6 17h12l-1.5-2V10a4.5 4.5 0 0 0-9 0v5L6 17Z" /><path d="M10 20h4" /><path d="M12 3v2" /></>
    case 'memory':
      return <><path d="M9 4a3 3 0 0 0-3 3v1a3 3 0 0 0-2 2.8A3.2 3.2 0 0 0 6 14a3 3 0 0 0 3 3h1V4H9Z" /><path d="M15 4a3 3 0 0 1 3 3v1a3 3 0 0 1 2 2.8A3.2 3.2 0 0 1 18 14a3 3 0 0 1-3 3h-1V4h1Z" /><path d="M8 9h2M14 9h2M8 13h2M14 13h2M10 17v3M14 17v3" /></>
    case 'knowledge':
      return <><path d="M4 5.5A3.5 3.5 0 0 1 7.5 2H11v18H7.5A3.5 3.5 0 0 0 4 23V5.5Z" /><path d="M20 5.5A3.5 3.5 0 0 0 16.5 2H13v18h3.5A3.5 3.5 0 0 1 20 23V5.5Z" /></>
    case 'news':
      return <><path d="M5 4h14v16H5z" /><path d="M8 8h8M8 12h8M8 16h5" /><path d="M3 7v11a2 2 0 0 0 2 2" /></>
    case 'business':
      return <><path d="M4 8h16v12H4z" /><path d="M9 8V5h6v3" /><path d="M4 13h16" /><path d="M11 13v2h2v-2" /></>
    case 'search':
      return <><circle cx="11" cy="11" r="6" /><path d="m16 16 5 5" /></>
    case 'settings':
      return <><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6V21h-4v-.1a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 3 14H3v-4h.1a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.6V3h4v.1a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.1v4H21a1.7 1.7 0 0 0-1.6 1Z" /></>
    case 'logout':
      return <><path d="M10 5H5v14h5" /><path d="M13 8l4 4-4 4M17 12H9" /></>
    case 'globe':
      return <><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" /></>
    case 'sparkle':
      return <><path d="m12 3 1.3 3.7L17 8l-3.7 1.3L12 13l-1.3-3.7L7 8l3.7-1.3L12 3Z" /><path d="m5 15 .8 2.2L8 18l-2.2.8L5 21l-.8-2.2L2 18l2.2-.8L5 15ZM19 13l.7 1.8 1.8.7-1.8.7L19 18l-.7-1.8-1.8-.7 1.8-.7L19 13Z" /></>
    case 'sunrise':
      return <><path d="M2 20h20M4 16h2M18 16h2M12 4v3M5.6 7.6l2 2M18.4 7.6l-2 2" /><path d="M7 16a5 5 0 0 1 10 0" /></>
    case 'clock':
      return <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>
    case 'target':
      return <><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="5" /><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" /></>
    case 'chart':
      return <><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /><path d="m4 8 5-4 6 4 5-5" /></>
    case 'send':
      return <path d="m3 11 18-8-8 18-2-7-8-3Z" />
    case 'trash':
      return <><path d="M4 7h16M9 7V4h6v3M7 7l1 14h8l1-14M10 11v6M14 11v6" /></>
    case 'user':
      return <><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></>
    case 'activity':
      return <path d="M3 12h4l2-5 4 10 2-5h6" />
    case 'homelab':
      return <><rect x="3" y="4" width="18" height="6" rx="2" /><rect x="3" y="14" width="18" height="6" rx="2" /><path d="M7 7h.01M7 17h.01M11 7h6M11 17h6" /></>
    case 'server':
      return <><rect x="3" y="3" width="18" height="8" rx="2" /><rect x="3" y="13" width="18" height="8" rx="2" /><path d="M7 7h.01M7 17h.01M11 7h6M11 17h6" /></>
    case 'container':
      return <><path d="M4 7 12 3l8 4-8 4-8-4Z" /><path d="m4 12 8 4 8-4" /><path d="m4 17 8 4 8-4" /></>
    case 'storage':
      return <><ellipse cx="12" cy="5" rx="8" ry="3" /><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5" /><path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" /></>
    case 'shield':
      return <><path d="M12 3 5 6v5c0 4.8 2.8 8.1 7 10 4.2-1.9 7-5.2 7-10V6l-7-3Z" /><path d="m9 12 2 2 4-4" /></>
  }
}

export default function Icon({
  name,
  size = 20,
  className,
  ...props
}: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
      {...props}
    >
      {paths(name)}
    </svg>
  )
}
