import { useEffect, useLayoutEffect, useRef } from 'react'
import { Outlet, useLocation } from 'react-router'

/**
 * Subtle native Web Animations API route transition.
 * No dependencies, no forced reflow and never applied to content text itself.
 */
export default function LiquidPageMotion() {
  const location = useLocation()
  const contentRef = useRef<HTMLElement>(null)
  useLayoutEffect(() => {
    // The authenticated mobile app uses an isolated scroll surface instead of
    // window/body scrolling. Reset it before the new route is painted.
    if (window.matchMedia('(max-width: 760px)').matches && contentRef.current) {
      contentRef.current.scrollTop = 0
    }
  }, [location.pathname])
  useEffect(() => {
    // On iPhone the user should see the new page immediately. A 330ms fade
    // made tab switches appear blocked even after navigation had completed.
    const el = contentRef.current
    if (!el || typeof el.animate !== 'function'
      || window.matchMedia('(prefers-reduced-motion: reduce)').matches
      || window.matchMedia('(max-width: 760px)').matches) return
    // The assistant's composer has a fixed mobile viewport. Animating a
    // transform on its ancestor creates a new containing block for position:fixed
    // in Safari and can move the composer underneath the floating dock.
    const frames = location.pathname === '/assistant'
      ? [{ opacity: .72 }, { opacity: 1 }]
      : [
          { opacity: .58, transform: 'translate3d(0,10px,0)' },
          { opacity: 1, transform: 'translate3d(0,0,0)' },
        ]
    const animation = el.animate(frames, { duration: 330, easing: 'cubic-bezier(.2,.9,.25,1)' })
    return () => animation.cancel()
  }, [location.pathname])

  return <main ref={contentRef} className="ah-main ah-liquid-main"><Outlet /></main>
}
