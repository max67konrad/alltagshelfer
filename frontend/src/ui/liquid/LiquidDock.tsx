import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import { NavLink, useLocation } from 'react-router'
import Icon from '../Icon'
import type { IconName } from '../Icon'

export type LiquidNavEntry = { to: string; label: string; icon: IconName; end?: boolean }
type Props = { main: LiquidNavEntry[]; secondary: LiquidNavEntry[] }

function reducedMotion() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/**
 * iOS-inspired compact dock with a real spring-integrated selection lens.
 * Non-primary routes stay accessible through the separate glass sheet.
 */
export default function LiquidDock({ main, secondary }: Props) {
  const location = useLocation()
  const [moreOpen, setMoreOpen] = useState(false)
  const navRef = useRef<HTMLElement>(null)
  const lensRef = useRef<HTMLSpanElement>(null)
  const firstMoreRef = useRef<HTMLAnchorElement>(null)
  const sheetRef = useRef<HTMLElement>(null)
  const moreButtonRef = useRef<HTMLButtonElement>(null)
  const kinematics = useRef({ x: 0, width: 0, vx: 0, vw: 0, initialized: false })
  const primary = main.slice(0, 4)
  const overflow = [...main.slice(4), ...secondary]
  const selected = primary.findIndex(tab => tab.to === location.pathname)
  // Opening the More sheet moves the selection lens onto More, even when the
  // underlying route is still a primary tab (e.g. Calendar).
  const activeIndex = moreOpen || selected < 0 ? 4 : selected
  const otherActive = overflow.some(tab => tab.to === location.pathname)

  useEffect(() => { setMoreOpen(false) }, [location.pathname])

  function closeMore() {
    setMoreOpen(false)
    // Restore keyboard focus to the control that opened the sheet.
    requestAnimationFrame(() => moreButtonRef.current?.focus())
  }

  useEffect(() => {
    const nav = navRef.current
    const lens = lensRef.current
    if (!nav || !lens) return
    let frame = 0
    let toX = 0
    let toWidth = 0
    let active = true

    function paint() {
      if (!active || !lens) return
      const state = kinematics.current
      if (reducedMotion()) {
        state.x = toX
        state.width = toWidth
      } else {
        state.vx = (state.vx + (toX - state.x) * 0.17) * 0.71
        state.vw = (state.vw + (toWidth - state.width) * 0.17) * 0.71
        state.x += state.vx
        state.width += state.vw
      }
      lens.style.width = Math.max(1, state.width) + 'px'
      lens.style.transform = 'translate3d(' + state.x + 'px, 0, 0)'
      if (Math.abs(toX - state.x) > 0.1 || Math.abs(toWidth - state.width) > 0.1
          || Math.abs(state.vx) > 0.1 || Math.abs(state.vw) > 0.1) {
        frame = requestAnimationFrame(paint)
      }
    }
    function measure() {
      if (!nav || !lens) return
      const links = nav.querySelectorAll<HTMLElement>('[data-liquid-tab]')
      const activeTab = links[activeIndex]
      if (!activeTab) return
      const navRect = nav.getBoundingClientRect()
      const tabRect = activeTab.getBoundingClientRect()
      toX = tabRect.left - navRect.left
      toWidth = tabRect.width
      const state = kinematics.current
      if (!state.initialized) {
        state.initialized = true
        state.x = toX
        state.width = toWidth
      }
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(paint)
    }
    measure()
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null
    if (observer && nav) observer.observe(nav)
    window.addEventListener('resize', measure, { passive: true })
    return () => {
      active = false
      cancelAnimationFrame(frame)
      observer?.disconnect()
      window.removeEventListener('resize', measure)
    }
  }, [activeIndex])

  useEffect(() => {
    if (!moreOpen) return
    const oldOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    firstMoreRef.current?.focus()
    const sheet = sheetRef.current
    if (sheet && !reducedMotion() && typeof sheet.animate === 'function') {
      sheet.animate([
        { transform: 'translateY(35px) scale(.96)', opacity: 0 },
        { transform: 'translateY(0) scale(1)', opacity: 1 },
      ], { duration: 370, easing: 'cubic-bezier(.18,.95,.3,1)', fill: 'none' })
    }
    const onResize = () => { if (window.innerWidth > 760) setMoreOpen(false) }
    window.addEventListener('resize', onResize)
    return () => {
      document.body.style.overflow = oldOverflow
      window.removeEventListener('resize', onResize)
    }
  }, [moreOpen])

  function onDockPointer(event: PointerEvent<HTMLElement>) {
    const bounds = event.currentTarget.getBoundingClientRect()
    const x = Math.round(event.clientX - bounds.left)
    const y = Math.round(event.clientY - bounds.top)
    event.currentTarget.style.setProperty('--liquid-pointer-x', x + 'px')
    event.currentTarget.style.setProperty('--liquid-pointer-y', y + 'px')
  }

  function onDialogKey(event: KeyboardEvent<HTMLElement>) {
    if (event.key === 'Escape') {
      event.preventDefault()
      closeMore()
    }
    if (event.key !== 'Tab') return
    const focusables = sheetRef.current?.querySelectorAll<HTMLElement>('a[href],button:not([disabled])')
    if (!focusables?.length) return
    const first = focusables[0]
    const last = focusables[focusables.length - 1]
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault()
      last.focus()
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault()
      first.focus()
    }
  }

  return <>
    <nav className="ah-liquid-dock ah-liquid-surface" ref={navRef}
      aria-label="Schnellnavigation" onPointerMove={onDockPointer}>
      <span className="ah-dock-lens" ref={lensRef} aria-hidden="true"/>
      {primary.map(tab => <NavLink key={tab.to} to={tab.to} end={tab.end} data-liquid-tab
        className={({ isActive }) => 'ah-liquid-tab' + (isActive ? ' is-active' : '')}
        onClick={() => setMoreOpen(false)}>
        <Icon name={tab.icon} size={21}/><span>{tab.label}</span>
      </NavLink>)}
      <button ref={moreButtonRef} type="button" data-liquid-tab className={'ah-liquid-tab ah-dock-more' + (otherActive || moreOpen ? ' is-active' : '')}
        aria-label="Weitere Bereiche öffnen" aria-expanded={moreOpen} aria-haspopup="dialog"
        onClick={() => setMoreOpen(value => !value)}>
        <Icon name="dashboard" size={21}/><span>Mehr</span>
      </button>
    </nav>
    {moreOpen && <div className="ah-liquid-more-overlay">
      <button type="button" className="ah-liquid-more-backdrop"
        aria-label="Weitere Bereiche schließen" onClick={closeMore}/>
      <section ref={sheetRef} role="dialog" aria-modal="true" aria-labelledby="ah-liquid-more-title"
        className="ah-liquid-more-sheet ah-liquid-surface" onKeyDown={onDialogKey}>
        <header className="ah-liquid-more-head">
          <div><span className="ah-card-kicker">ALLTAGSHELFER</span>
            <h2 id="ah-liquid-more-title">Weitere Bereiche</h2></div>
          <button className="ah-icon-btn" type="button" aria-label="Schließen"
            onClick={closeMore}><Icon name="logout" size={19}/></button>
        </header>
        <div className="ah-liquid-more-grid">
          {overflow.map((tab, index) => <NavLink key={tab.to} ref={index === 0 ? firstMoreRef : undefined}
            className={({ isActive }) => 'ah-liquid-more-link' + (isActive ? ' is-active' : '')}
            to={tab.to} onClick={() => setMoreOpen(false)}>
            <span className="ah-liquid-more-icon"><Icon name={tab.icon} size={23}/></span>
            <span>{tab.label}</span>
          </NavLink>)}
        </div>
      </section>
    </div>}
  </>
}
