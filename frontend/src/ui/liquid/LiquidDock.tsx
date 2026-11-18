import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, MouseEvent, PointerEvent, TouchEvent } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router'
import Icon from '../Icon'
import type { IconName } from '../Icon'
import { isDockTap, type DockTouchPoint } from './dockTouch'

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
  const navigate = useNavigate()
  const [moreOpen, setMoreOpen] = useState(false)
  const navRef = useRef<HTMLElement>(null)
  const lensRef = useRef<HTMLSpanElement>(null)
  const firstMoreRef = useRef<HTMLAnchorElement>(null)
  const sheetRef = useRef<HTMLElement>(null)
  const moreButtonRef = useRef<HTMLButtonElement>(null)
  const touchStart = useRef<{ point: DockTouchPoint; destination: string } | null>(null)
  const handledTouch = useRef<{ destination: string; until: number } | null>(null)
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

  function onDockTouchStart(event: TouchEvent<HTMLElement>) {
    if (event.touches.length !== 1) { touchStart.current = null; return }
    const link = (event.target as Element).closest<HTMLElement>('[data-liquid-tab]')
    const destination = link?.dataset.liquidTo
    const touch = event.touches[0]
    if (destination) {
      // A touch on the dock means the user wants to leave the scrolling page.
      // On iOS, setting a scroll container's current offset also ends its
      // kinetic scrolling; keep the position unchanged while ending momentum.
      const content = document.querySelector<HTMLElement>('.ah-liquid-main')
      if (content) content.scrollTop = content.scrollTop
    }
    touchStart.current = destination
      ? { point: { x: touch.clientX, y: touch.clientY, time: performance.now(), id: touch.identifier }, destination }
      : null
  }

  function onDockTouchMove(event: TouchEvent<HTMLElement>) {
    const start = touchStart.current
    const touch = event.touches[0]
    if (!start || event.touches.length !== 1 || !touch || touch.identifier !== start.point.id
      || Math.hypot(touch.clientX - start.point.x, touch.clientY - start.point.y) > 15) {
      touchStart.current = null
    }
  }

  function onDockTouchEnd(event: TouchEvent<HTMLElement>) {
    const start = touchStart.current
    touchStart.current = null
    if (!start || event.changedTouches.length !== 1) return
    const touch = event.changedTouches[0]
    const link = (event.target as Element).closest<HTMLElement>('[data-liquid-tab]')
    const destination = link?.dataset.liquidTo
    if (destination !== start.destination || !isDockTap(start.point, {
      x: touch.clientX, y: touch.clientY, time: performance.now(), id: touch.identifier,
    })) return
    // This route action does not rely on the click synthesized by iOS WebKit.
    // During momentum scrolling Safari may swallow that click entirely.
    // Suppress a second synthetic click if WebKit does generate one.
    if (event.cancelable) event.preventDefault()
    handledTouch.current = { destination, until: performance.now() + 850 }
    if (destination === 'more') setMoreOpen(open => !open)
    else {
      setMoreOpen(false)
      if (location.pathname !== destination) navigate(destination)
    }
  }

  function skipSyntheticClick(event: MouseEvent<HTMLElement>, destination: string): boolean {
    const handled = handledTouch.current
    if (!handled || handled.destination !== destination || performance.now() > handled.until) return false
    handledTouch.current = null
    event.preventDefault()
    return true
  }

  function onDockPointer(event: PointerEvent<HTMLElement>) {
    // Finger movement during scroll must NOT measure the dock's rectangle or
    // update highlights on every pointermove (WebKit layout thrashing).
    if (event.pointerType === 'touch') return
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
      aria-label="Schnellnavigation" onPointerMove={onDockPointer}
      onTouchStart={onDockTouchStart} onTouchMove={onDockTouchMove}
      onTouchEnd={onDockTouchEnd}
      onTouchCancel={() => { touchStart.current = null }}>
      <span className="ah-dock-material" aria-hidden="true" />
      <span className="ah-dock-lens" ref={lensRef} aria-hidden="true"/>
      {primary.map(tab => <NavLink key={tab.to} to={tab.to} end={tab.end} data-liquid-tab data-liquid-to={tab.to}
        className={({ isActive }) => 'ah-liquid-tab' + (isActive ? ' is-active' : '')}
        onClick={event => { if (skipSyntheticClick(event, tab.to)) return; setMoreOpen(false) }}>
        <Icon name={tab.icon} size={21}/><span>{tab.label}</span>
      </NavLink>)}
      <button ref={moreButtonRef} type="button" data-liquid-tab data-liquid-to="more" className={'ah-liquid-tab ah-dock-more' + (otherActive || moreOpen ? ' is-active' : '')}
        aria-label="Weitere Bereiche öffnen" aria-expanded={moreOpen} aria-haspopup="dialog"
        onClick={event => { if (skipSyntheticClick(event, 'more')) return; setMoreOpen(value => !value) }}>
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
