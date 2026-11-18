/** Shared brand artwork: identical to the iPhone Home Screen and PWA icon. */
interface BrandMarkProps {
  size?: number
  className?: string
}

export default function BrandMark({ size = 40, className = '' }: BrandMarkProps) {
  return <img
    className={className}
    src="/icons/alltagshelfer-ah-192.png?v=0.17.1"
    width={size}
    height={size}
    alt=""
    aria-hidden="true"
    decoding="async"
  />
}
