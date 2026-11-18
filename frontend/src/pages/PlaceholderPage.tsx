interface Props {
  eyebrow: string
  title: string
  description: string
}


export default function PlaceholderPage({
  eyebrow,
  title,
  description,
}: Props) {
  return (
    <div className="placeholder-page">
      <span className="eyebrow">
        {eyebrow}
      </span>

      <h1>{title}</h1>

      <p>
        {description}
      </p>

      <div className="placeholder-card">
        Dieser Bereich ist vorbereitet
        und wird in einer der nächsten
        Phasen funktional ausgebaut.
      </div>
    </div>
  )
}
