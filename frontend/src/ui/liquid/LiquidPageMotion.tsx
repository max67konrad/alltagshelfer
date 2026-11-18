import { useEffect, useRef } from 'react'
import { Outlet, useLocation } from 'react-router'

/**
 * Subtle native Web Animations API route transition.
 * No dependencies, no forced reflow and never applied to content text itself.
 */
export default function LiquidPageMotion() {
  const location = useLocation()
  const contentRef = useRef<HTMLElement>(null)
  useEffect(() => {
    const el = contentRef.current
    if (!el || typeof el.animate !== 'function'
      || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const animation = el.animate([
      { opacity: .58, transform: 'translate3d(0,10px,0)' },
      { opacity: 1, transform: 'translate3d(0,0,0)' },
    ], { duration: 330, easing: 'cubic-bezier(.2,.9,.25,1)' })
    return () => animation.cancel()
  }, [location.pathname])

  return <main ref={contentRef} className="ah-main ah-liquid-main"><Outlet /></main>
}
