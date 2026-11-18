interface RobotMarkProps {
  compact?: boolean
  className?: string
}

export default function RobotMark({ compact = false, className = '' }: RobotMarkProps) {
  return (
    <span className={`robot-mark${compact ? ' compact' : ''} ${className}`.trim()} aria-hidden="true">
      <span className="robot-mark-orbit orbit-one" />
      <span className="robot-mark-orbit orbit-two" />
      <span className="robot-mark-antenna"><i /></span>
      <span className="robot-mark-head">
        <span className="robot-mark-screen">
          <i className="eye left" />
          <i className="eye right" />
          <i className="robot-smile" />
        </span>
      </span>
      <span className="robot-mark-body" />
      <span className="robot-mark-particle p1" />
      <span className="robot-mark-particle p2" />
      <span className="robot-mark-particle p3" />
    </span>
  )
}
