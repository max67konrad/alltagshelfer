import { useCallback, useRef } from 'react'
import type { PointerEvent } from 'react'

/** GPU-friendly moving highlight. The DOM stays a normal accessible control. */
export function useLiquidPointer<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const raf = useRef(0)
  const move = useCallback((event: PointerEvent<T>) => {
    const el = ref.current
    if (!el) return
    const box = el.getBoundingClientRect()
    const x = ((event.clientX - box.left) / Math.max(box.width, 1)) * 100
    const y = ((event.clientY - box.top) / Math.max(box.height, 1)) * 100
    cancelAnimationFrame(raf.current)
    raf.current = requestAnimationFrame(() => {
      el.style.setProperty('--liquid-x', x.toFixed(1) + '%')
      el.style.setProperty('--liquid-y', y.toFixed(1) + '%')
    })
  }, [])
  const leave = useCallback(() => {
    cancelAnimationFrame(raf.current)
    const el = ref.current
    if (!el) return
    el.style.removeProperty('--liquid-x')
    el.style.removeProperty('--liquid-y')
  }, [])
  return { ref, onPointerMove: move, onPointerLeave: leave }
}
