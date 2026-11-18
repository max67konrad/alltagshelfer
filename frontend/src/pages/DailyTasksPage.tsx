import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { createGlobalTask, getTasks, updateGlobalTask } from '../taskApi'
import type { GlobalTask, ProjectTaskPriority } from '../types'
import Icon from '../ui/Icon'
import { dateTimeInput, errorMessage, isDue, shortDate } from './dailyUtils'

export default function DailyTasksPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [tasks, setTasks] = useState<GlobalTask[]>([])
  const [title, setTitle] = useState('')
  const [due, setDue] = useState('')
  const [priority, setPriority] = useState<ProjectTaskPriority>('normal')
  const [form, setForm] = useState(searchParams.has('new'))
  const [showDone, setShowDone] = useState(false)
  const [saving, setSaving] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const load = useCallback(async () => {
    try { const data = await getTasks(showDone ? 'personal_all' : 'personal'); setTasks(data.filter(x => x.project_title === 'Alltagshelfer · Persönliche Aufgaben' && x.status !== 'archived')) }
    catch(err) { setError(errorMessage(err)) } finally { setLoading(false) }
  }, [showDone])
  useEffect(() => { void load() }, [load])
  useEffect(() => { if (searchParams.has('new')) { setForm(true); setSearchParams({}, {replace:true}) } }, [searchParams, setSearchParams])
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!title.trim() || saving) return
    setSaving(true); setError('')
    try { await createGlobalTask({ title: title.trim(), due_date: due ? new Date(due).toISOString() : null, priority }); setTitle(''); setDue(''); setPriority('normal'); setForm(false); await load() }
    catch(err) { setError(errorMessage(err)) } finally { setSaving(false) }
  }
  async function toggle(task: GlobalTask) {
    try { await updateGlobalTask(task.id, {status: task.status === 'done' ? 'todo' : 'done'}); await load() }
    catch(err) { setError(errorMessage(err)) }
  }
  return <div className="ah-page">
    <div className="ah-page-heading"><div><span className="ah-kicker">WENIGER IM KOPF</span><h1>Meine <em>Aufgaben.</em></h1><p>Alles, was du noch erledigen willst.</p></div><button type="button" className="ah-primary-action" onClick={() => setForm(v=>!v)}><Icon name="tasks" size={17}/> Neue Aufgabe</button></div>
    {form && <form className="ah-card ah-creation-form" onSubmit={create}><h2>Aufgabe hinzufügen</h2><label>Titel<input placeholder="Was steht an?" required maxLength={300} value={title} onChange={e=>setTitle(e.target.value)} autoFocus /></label><div className="ah-fields-2"><label>Fällig (optional)<input type="datetime-local" value={due} min={dateTimeInput(new Date())} onChange={e=>setDue(e.target.value)}/></label><label>Priorität<select value={priority} onChange={e=>setPriority(e.target.value as ProjectTaskPriority)}><option value="normal">Normal</option><option value="high">Wichtig</option><option value="low">Niedrig</option></select></label></div><div className="ah-form-actions"><button type="button" className="ah-secondary-action" onClick={()=>setForm(false)}>Abbrechen</button><button type="submit" disabled={saving || !title.trim()} className="ah-primary-action">{saving?'Speichern ...':'Aufgabe speichern'}</button></div></form>}
    {error && <div className="ah-notice ah-error" role="alert">{error}</div>}
    <section className="ah-card"><div className="ah-section-heading"><div><span className="ah-card-kicker">DEIN ÜBERBLICK</span><h2>{showDone ? 'Alle persönlichen Aufgaben' : 'Noch zu erledigen'}</h2></div><label className="ah-small-toggle"><input type="checkbox" checked={showDone} onChange={e => {setShowDone(e.target.checked);setLoading(true)}}/> Erledigte</label></div>
      {loading && <div className="ah-empty">Aufgaben werden geladen ...</div>}
      {!loading && tasks.length===0 && <div className="ah-empty"><Icon name="tasks" size={26}/><p>Hier ist noch alles frei. Leg deine erste Aufgabe an.</p></div>}
      <div className="ah-task-list">{tasks.map(task => <div key={task.id} className={`ah-task ${task.status==='done'?'is-done':''}`}><button type="button" className={`ah-check ${task.status==='done'?'is-checked':''}`} onClick={() => void toggle(task)} aria-label={`Aufgabe ${task.status==='done'?'wieder öffnen':'erledigen'}: ${task.title}`}>{task.status==='done'?'✓':''}</button><div><b>{task.title}</b><small className={isDue(task.due_date) && task.status!=='done'?'ah-overdue':''}>{task.due_date ? shortDate(task.due_date) : 'Kein Datum'}</small></div><span className={`ah-priority ${task.priority}`} /></div>)}</div>
    </section>
  </div>
}
