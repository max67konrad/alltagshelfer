/**
 * Direction-sensitive visibility for the mobile floating top bar.
 * Pure and deterministic so scroll behaviour is testable without a browser.
 * The page content is never scrolled programmatically by this helper.
 */
export type HeaderScrollState = {
  y: number
  direction: -1 | 0 | 1
  distance: number
  hidden: boolean
}

export function initialHeaderScrollState(y = 0): HeaderScrollState {
  return { y: Math.max(0, y), direction: 0, distance: 0, hidden: false }
}

export function nextHeaderScrollState(state: HeaderScrollState, position: number): HeaderScrollState {
  const y = Number.isFinite(position) ? Math.max(0, position) : state.y
  if (y <= 32) return initialHeaderScrollState(y)

  const delta = y - state.y
  if (Math.abs(delta) < 0.7) return { ...state, y }
  const direction: -1 | 1 = delta > 0 ? 1 : -1
  const distance = direction === state.direction
    ? Math.min(120, state.distance + Math.abs(delta))
    : Math.abs(delta)

  // A deliberate downward movement hides the header. Tiny scroll jitter should
  // not make it flicker. The bar stays visible near the beginning of a page.
  if (!state.hidden && direction === 1 && y > 115 && distance >= 22) {
    return { y, direction, distance: 0, hidden: true }
  }

  // A slight upward gesture is enough to bring actions back immediately,
  // even halfway down a long list.
  if (state.hidden && direction === -1 && distance >= 9) {
    return { y, direction, distance: 0, hidden: false }
  }

  return { y, direction, distance, hidden: state.hidden }
}
