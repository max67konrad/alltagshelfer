import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { createNote, getNotes, updateNote } from '../noteApi'
import type { Note } from '../types'
import Icon from '../ui/Icon'
import { errorMessage } from './dailyUtils'

export default function DailyNotesPage() {
  const [items, setItems] = useState<Note[]>([])
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [selected, setSelected] = useState<number | null>(null)
  const [open, setOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const load = useCallback(async()=>{try{setItems((await getNotes(undefined,'personal')))}catch(err){setError(errorMessage(err))}finally{setLoading(false)}},[])
  useEffect(()=>{void load()},[load])
  function edit(note: Note){setSelected(note.id);setTitle(note.title);setContent(note.content);setOpen(true)}
  function fresh(){setSelected(null);setTitle('');setContent('');setOpen(true)}
  async function save(event: FormEvent<HTMLFormElement>){event.preventDefault();if(!title.trim())return;setSaving(true);setError('');try{if(selected!==null)await updateNote(selected,{title:title.trim(),content});else await createNote({title:title.trim(),content});setOpen(false);setSelected(null);await load()}catch(err){setError(errorMessage(err))}finally{setSaving(false)}}
  return <div className="ah-page"><div className="ah-page-heading"><div><span className="ah-kicker">GEDANKEN FESTHALTEN</span><h1>Meine <em>Notizen.</em></h1><p>Kleine Gedanken, ohne daraus gleich ein Projekt zu machen.</p></div><button className="ah-primary-action" type="button" onClick={fresh}><Icon name="notes" size={18}/> Neue Notiz</button></div>
  {open&&<form className="ah-card ah-creation-form" onSubmit={save}><h2>{selected?'Notiz bearbeiten':'Neue Notiz'}</h2><label>Titel<input required maxLength={200} placeholder="Eine kurze Überschrift" value={title} onChange={e=>setTitle(e.target.value)} autoFocus/></label><label>Inhalt<textarea rows={6} value={content} onChange={e=>setContent(e.target.value)} placeholder="Was möchtest du festhalten?"/></label><div className="ah-form-actions"><button type="button" className="ah-secondary-action" onClick={()=>setOpen(false)}>Abbrechen</button><button className="ah-primary-action" disabled={saving||!title.trim()}>Speichern</button></div></form>}
  {error&&<div className="ah-notice ah-error" role="alert">{error}</div>}
  <div className="ah-notes-grid">{loading&&<p className="ah-muted">Notizen werden geladen ...</p>}{!loading&&items.length===0&&<section className="ah-card ah-empty"><Icon name="notes" size={25}/><p>Noch keine persönlichen Notizen.</p></section>}{items.map(note=><button type="button" key={note.id} className="ah-card ah-note-card" onClick={()=>edit(note)}><span className="ah-card-kicker">NOTIZ</span><h2>{note.title}</h2><p>{note.content||'Ohne Inhalt'}</p><small>Tippen zum Bearbeiten</small></button>)}</div>
  </div>
}
