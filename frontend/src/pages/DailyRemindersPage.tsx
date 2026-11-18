import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { createReminder, getReminders, updateReminder } from '../reminderApi'
import type { ReminderRepeat, Reminder } from '../types'
import Icon from '../ui/Icon'
import { dateTimeInput, errorMessage, shortDate, snoozedUntil } from './dailyUtils'

export default function DailyRemindersPage() {
  const [params, setParams] = useSearchParams()
  const [items, setItems] = useState<Reminder[]>([])
  const [form, setForm] = useState(params.has('new'))
  const [title, setTitle] = useState('')
  const [message, setMessage] = useState('')
  const [due, setDue] = useState(dateTimeInput(new Date(Date.now()+3600000)))
  const [repeat, setRepeat] = useState<ReminderRepeat | ''>('')
  const [showDone, setShowDone] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [pendingIds, setPendingIds] = useState<number[]>([])
  const [error, setError] = useState('')
  const load = useCallback(async()=> { try { setItems(await getReminders(showDone)) } catch(err) {setError(errorMessage(err))} finally {setLoading(false)} },[showDone])
  useEffect(()=> {void load()},[load])
  useEffect(()=> {if(params.has('new')){setForm(true);setParams({}, {replace:true})}},[params,setParams])
  async function create(event: FormEvent<HTMLFormElement>) {event.preventDefault();if(!title.trim()||!due) return; setSaving(true);setError(''); try {await createReminder({title:title.trim(), message: message.trim()||null, due_at:new Date(due).toISOString(), repeat_rule:repeat||null});setTitle('');setMessage('');setRepeat('');setForm(false);await load()} catch(err){setError(errorMessage(err))}finally{setSaving(false)}}
  async function snooze(item:Reminder, minutes:number){
    if (pendingIds.includes(item.id)) return
    setPendingIds(ids=>[...ids,item.id]);setError('')
    try {
      const updated = await updateReminder(item.id,{due_at:snoozedUntil(item.due_at,minutes),status:'pending'})
      setItems(items=>items.map(current=>current.id===item.id?updated:current))
    } catch(err) {setError(errorMessage(err))}
    finally {setPendingIds(ids=>ids.filter(id=>id!==item.id))}
  }
  async function markDone(item: Reminder) {try {await updateReminder(item.id,{status:item.status==='pending'?'done':'pending'});await load()}catch(err){setError(errorMessage(err))}}
  return <div className="ah-page"><div className="ah-page-heading"><div><span className="ah-kicker">DU VERGISST NICHTS</span><h1>Erinner<em>ungen.</em></h1><p>Per Telegram und – nach Einrichtung – auch direkt aufs iPhone.</p></div><button type="button" className="ah-primary-action" onClick={()=>setForm(!form)}><Icon name="reminders" size={18}/> Neue Erinnerung</button></div>
    {form&&<form className="ah-card ah-creation-form" onSubmit={create}><h2>Woran soll ich dich erinnern?</h2><label>Titel<input required maxLength={200} value={title} onChange={e=>setTitle(e.target.value)} placeholder="z. B. Paket abholen" autoFocus /></label><label>Notiz (optional)<textarea rows={2} value={message} onChange={e=>setMessage(e.target.value)} placeholder="Weitere Informationen"/></label><div className="ah-fields-2"><label>Wann?<input required type="datetime-local" value={due} onChange={e=>setDue(e.target.value)}/></label><label>Wiederholung<select value={repeat} onChange={e=>setRepeat(e.target.value as ReminderRepeat|'')}><option value="">Einmalig</option><option value="daily">Täglich</option><option value="weekly">Wöchentlich</option><option value="monthly">Monatlich</option></select></label></div><div className="ah-form-actions"><button type="button" className="ah-secondary-action" onClick={()=>setForm(false)}>Abbrechen</button><button className="ah-primary-action" disabled={saving||!title.trim()||!due}>{saving?'Wird gespeichert ...':'Erinnerung speichern'}</button></div></form>}
    {error&&<div className="ah-notice ah-error" role="alert">{error}</div>}
    <section className="ah-card"><div className="ah-section-heading"><div><span className="ah-card-kicker">DEIN ZEITPLAN</span><h2>Anstehende Erinnerungen</h2></div><label className="ah-small-toggle"><input type="checkbox" checked={showDone} onChange={e=>{setLoading(true);setShowDone(e.target.checked)}}/> Erledigte</label></div>
      {loading&&<p className="ah-muted">Erinnerungen werden geladen ...</p>}{!loading&&items.length===0&&<div className="ah-empty"><Icon name="reminders" size={28}/><p>Keine Erinnerungen gespeichert.</p></div>}
      {items.map(item=><div className="ah-reminder-row ah-reminder-full" key={item.id}><span className="ah-reminder-icon"><Icon name="reminders" size={18}/></span><div><b>{item.title}</b><small>{shortDate(item.due_at)} · {item.repeat_rule ? ({daily:'Täglich',weekly:'Wöchentlich',monthly:'Monatlich'}[item.repeat_rule]) : 'Einmalig'}</small>{item.message&&<p>{item.message}</p>}{item.status==='pending'&&<div className="ah-reminder-snooze"><button type="button" disabled={pendingIds.includes(item.id)} onClick={()=>void snooze(item,15)}>+15 Min.</button><button type="button" disabled={pendingIds.includes(item.id)} onClick={()=>void snooze(item,60)}>+1 Std.</button></div>}</div><button className="ah-icon-btn" type="button" onClick={()=>void markDone(item)} title={item.status==='pending'?'Erledigen':'Reaktivieren'} aria-label="Erinnerung umschalten"><Icon name="tasks" size={17}/></button></div>)}
    </section></div>
}
