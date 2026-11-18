/** Same restrained assistant mark as favicon.svg and PWA assets. */
interface BrandMarkProps {
  size?: number
  className?: string
}

export default function BrandMark({ size = 40, className = '' }: BrandMarkProps) {
  return <svg
    className={className} width={size} height={size} viewBox="0 0 96 96"
    role="img" aria-label="Alltagshelfer" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <linearGradient id="ah-brand-fill" x1="0" y1="0" x2="1" y2="1">
        <stop stopColor="#344a81" />
        <stop offset="1" stopColor="#655898" />
      </linearGradient>
    </defs>
    <rect width="96" height="96" rx="23" fill="url(#ah-brand-fill)" />
    <path d="M48 23.5c2.2 12.4 8.1 18.3 20.5 20.5-12.4 2.2-18.3 8.1-20.5 20.5-2.2-12.4-8.1-18.3-20.5-20.5 12.4-2.2 18.3-8.1 20.5-20.5Z" fill="#f4f7ff" />
    <circle cx="27" cy="65" r="4.5" fill="#d8e0ff" />
    <circle cx="70" cy="27" r="4" fill="#d8e0ff" />
    <circle cx="72" cy="69" r="3" fill="#d8e0ff" />
  </svg>
}
