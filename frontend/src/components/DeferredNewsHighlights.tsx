import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import Icon from '../ui/Icon'

const NewsHighlights = lazy(() => import('./NewsHighlights'))

/** News is optional and well below the daily priorities. Don't fetch it
 * until the user is about to see it. The inner scroll pane is supported
 * automatically by IntersectionObserver's viewport intersection.
 */
export default function DeferredNewsHighlights() {
  const holder = useRef<HTMLDivElement>(null)
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') {
      setVisible(true)
      return
    }
    const target = holder.current
    if (!target) return
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        setVisible(true)
        observer.disconnect()
      }
    }, { rootMargin: '240px 0px' })
    observer.observe(target)
    return () => observer.disconnect()
  }, [])

  return <div ref={holder} className="ah23-news-slot" aria-label="Nachrichten auf deiner Startseite">
    {visible
      ? <Suspense fallback={<div className="ah-card ah23-news-placeholder"><Icon name="news" size={20}/> Nachrichten werden vorbereitet …</div>}>
          <NewsHighlights />
        </Suspense>
      : <div className="ah-card ah23-news-placeholder" aria-hidden="true">
          <Icon name="news" size={20}/> Nachrichten erscheinen beim Herunterscrollen.
        </div>}
  </div>
}
