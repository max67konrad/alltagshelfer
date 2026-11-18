import { Link } from 'react-router'
import type { CalendarEvent, GlobalTask, Reminder } from '../types'
import Icon from '../ui/Icon'
import { buildMorningPlan } from './morningPlan'

type Props = {
  now: Date
  tasks: GlobalTask[]
  reminders: Reminder[]
  events: CalendarEvent[]
  calendarLoaded: boolean
  onStartTask: (task: GlobalTask) => void
  onFinishTask: (task: GlobalTask) => void
  onSnooze: (reminder: Reminder, minutes: number) => void
  workingTaskId: number | null
  snoozingIds: number[]
}

const at = (value: Date | string) => new Intl.DateTimeFormat('de-DE', {
  hour: '2-digit', minute: '2-digit',
}).format(typeof value === 'string' ? new Date(value) : value)

export default function MorningCockpit({
  now, tasks, reminders, events, calendarLoaded,
  onStartTask, onFinishTask, onSnooze, workingTaskId, snoozingIds,
}: Props) {
  const plan = buildMorningPlan(tasks, reminders, events, now)
  const urgentReminder = plan.reminder && new Date(plan.reminder.due_at).getTime() <= now.getTime()
    ? plan.reminder : null
  const nextEvent = plan.nextEvent
  const appointmentToday = nextEvent && new Date(nextEvent.start_at).getTime() > now.getTime()
  return <section className="ah17-morning" aria-label="Tagesstart und wichtigste Schritte">
    <div className="ah17-morning-top">
      <div>
        <span className="ah-card-kicker">DEIN TAGESSTART</span>
        <h2>Was jetzt wirklich wichtig ist</h2>
      </div>
      <span className="ah17-morning-date">{new Intl.DateTimeFormat('de-DE', {
        weekday: 'long', day: 'numeric', month: 'long',
      }).format(now)}</span>
    </div>
    <div className="ah17-morning-main">
      <span className="ah17-morning-icon"><Icon name="target" size={21}/></span>
      <div>
        <small>EMPFOHLENER NÄCHSTER SCHRITT</small>
        <h3>{plan.headline}</h3>
        <p>{plan.detail}</p>
      </div>
    </div>
    <div className="ah17-morning-pulse" aria-label="Heute fällig">
      <span><b>{plan.overdueTasks}</b> überfällige Aufgaben</span>
      <span><b>{plan.overdueReminders}</b> fällige Erinnerungen</span>
      <span><b>{events.length}</b> Termine heute</span>
    </div>
    <div className="ah17-morning-actions">
      {urgentReminder && <div className="ah17-morning-action">
        <span className="ah17-morning-bullet"><Icon name="reminders" size={18}/></span>
        <div className="ah17-morning-copy">
          <b>{urgentReminder.title}</b>
          <small>Erinnerung fällig seit {at(urgentReminder.due_at)}</small>
        </div>
        <button type="button" className="ah17-mini-button" disabled={snoozingIds.includes(urgentReminder.id)}
          onClick={() => onSnooze(urgentReminder, 15)}>+15 Min.</button>
      </div>}
      {plan.task && <div className="ah17-morning-action">
        <span className="ah17-morning-bullet"><Icon name="tasks" size={18}/></span>
        <div className="ah17-morning-copy">
          <b>{plan.task.title}</b>
          <small>{plan.task.status === 'doing' ? 'Bereits angefangen' :
            plan.task.due_date ? 'Fällig: ' + new Intl.DateTimeFormat('de-DE', {
              day: '2-digit', month: '2-digit',
            }).format(new Date(plan.task.due_date)) : 'Noch ohne Fälligkeitsdatum'}</small>
        </div>
        {plan.task.status === 'doing'
          ? <button type="button" className="ah17-mini-button" disabled={workingTaskId === plan.task.id}
              onClick={() => onFinishTask(plan.task!)}>Erledigt</button>
          : <button type="button" className="ah17-mini-button ah17-mini-primary"
              disabled={workingTaskId === plan.task.id}
              onClick={() => onStartTask(plan.task!)}>Starten</button>}
      </div>}
      {appointmentToday && <Link className="ah17-morning-action ah17-morning-link" to="/calendar">
        <span className="ah17-morning-bullet"><Icon name="calendar" size={18}/></span>
        <div className="ah17-morning-copy">
          <b>{nextEvent.title}</b>
          <small>{at(nextEvent.start_at)} Uhr · Nächster Termin</small>
        </div>
        <Icon name="clock" size={17}/>
      </Link>}
      {calendarLoaded && plan.freeWindow && <div className="ah17-morning-free">
        <Icon name="clock" size={17}/>
        <span>Freies Zeitfenster: <b>{at(plan.freeWindow.start)}–{at(plan.freeWindow.end)} Uhr</b></span>
        <Link to="/calendar">Kalender öffnen</Link>
      </div>}
      {!calendarLoaded && <p className="ah-muted ah17-morning-warning">
        Kalenderdaten konnten nicht vollständig geladen werden. Zeitfenster werden daher nicht geschätzt.
      </p>}
      {!urgentReminder && !plan.task && !nextEvent && <div className="ah17-morning-empty">
        Du hast nichts Dringendes offen. Erfasse eine Sache, die du heute schaffen möchtest.
      </div>}
    </div>
    <div className="ah17-morning-footer">
      <Link to="/?capture=task"><Icon name="plus" size={16}/> Aufgabe hinzufügen</Link>
      <Link to="/?capture=reminder"><Icon name="reminders" size={16}/> Erinnerung</Link>
      <Link to="/assistant"><Icon name="sparkle" size={16}/> Assistent fragen</Link>
    </div>
  </section>
}
