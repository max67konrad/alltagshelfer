/** A dock tap must be recognized independently from Safari's synthesized click.
 * iOS can consume the first click to stop scroll momentum. Touchend still
 * allows deliberate taps without navigating during swipe gestures.
 */
export interface DockTouchPoint { x: number; y: number; time: number; id: number }

export function isDockTap(
  start: DockTouchPoint,
  end: DockTouchPoint,
): boolean {
  if (start.id !== end.id || !Number.isFinite(start.time) || !Number.isFinite(end.time)) return false
  const duration = end.time - start.time
  if (duration < 0 || duration > 650) return false
  return Math.hypot(end.x - start.x, end.y - start.y) <= 15
}
