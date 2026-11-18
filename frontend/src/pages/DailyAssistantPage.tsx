import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  deleteAssistantConversation, getAssistantConversationMessages,
  getAssistantConversations, renameAssistantConversation, sendAssistantMessage,
} from '../centralAssistantApi'
import type { AssistantConversation, CentralAssistantMessage } from '../types'
import Icon from '../ui/Icon'
import AIModelControl from '../components/AIModelControl'
import { errorMessage } from './dailyUtils'
import VoiceInput from '../components/VoiceInput'
import { speakGerman, stopSpeech, supportsSpeechOutput } from '../speechOutput'

const prompts = ['Was steht heute an?', 'Welche Erinnerungen stehen an?', 'Ist im Homelab alles okay?', 'Was sollte ich als Nächstes tun?']
const ACTIVE_CHAT_KEY = 'alltagshelfer-active-conversation-v0141'

// Run once per JavaScript page lifecycle, NOT every time the route is visited.
// A hard reload retains the current conversation; a fresh PWA launch starts a
// new draft, without creating an empty row on the server.
let chatBootInitialized = false
function initiallySelectedConversation(): number | null {
  if (!chatBootInitialized) {
    chatBootInitialized = true
    const navigation = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming | undefined
    if (navigation?.type !== 'reload') sessionStorage.removeItem(ACTIVE_CHAT_KEY)
  }
  const stored = Number(sessionStorage.getItem(ACTIVE_CHAT_KEY))
  return Number.isSafeInteger(stored) && stored > 0 ? stored : null
}

function setActiveChat(id: number | null) {
  if (id === null) sessionStorage.removeItem(ACTIVE_CHAT_KEY)
  else sessionStorage.setItem(ACTIVE_CHAT_KEY, String(id))
}

export default function DailyAssistantPage() {
  const [conversations, setConversations] = useState<AssistantConversation[]>([])
  const [activeId, setActiveId] = useState<number | null>(() => initiallySelectedConversation())
  const [messages, setMessages] = useState<CentralAssistantMessage[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [error, setError] = useState('')
  const [pendingText, setPendingText] = useState('')
  const [voicePanelOpen, setVoicePanelOpen] = useState(false)
  const [readReplies, setReadReplies] = useState(false)
  const logRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let current = true
    const bootstrap = async () => {
      try {
        const list = await getAssistantConversations()
        if (!current) return
        setConversations(list)
        if (activeId !== null && list.some(item => item.id === activeId)) {
          const history = await getAssistantConversationMessages(activeId)
          if (current) setMessages(history)
        } else {
          if (activeId !== null) setActiveChat(null)
          if (current) setActiveId(null)
        }
      } catch (err) { if (current) setError(errorMessage(err, 'Chats konnten nicht geladen werden.')) }
      finally { if (current) setLoading(false) }
    }
    void bootstrap()
    return () => { current = false }
    // Mount only: selecting a chat explicitly loads it below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => () => stopSpeech(), [])

  useEffect(() => {
    const log = logRef.current
    if (log) log.scrollTop = log.scrollHeight
  }, [messages, sending, pendingText])

  async function submit(text: string) {
    const content = text.trim()
    if (!content || sending || loading) return
    setSending(true); setError(''); setPendingText(content); setInput('')
    try {
      const result = await sendAssistantMessage(content, null, activeId, activeId === null)
      setMessages(current => [...current, result.user_message, result.assistant_message])
      if (readReplies) speakGerman(result.assistant_message.content)
      setActiveId(result.conversation_id)
      setActiveChat(result.conversation_id)
      // Updating the list must never turn a successful send into an error.
      void getAssistantConversations().then(setConversations).catch(() => {})
    } catch (err) {
      setInput(content)
      setError(errorMessage(err, 'Antwort fehlgeschlagen'))
    } finally { setPendingText(''); setSending(false) }
  }

  function newChat() {
    if (sending) return
    stopSpeech()
    setActiveId(null); setActiveChat(null); setMessages([]); setInput('')
    setError(''); setHistoryOpen(false)
  }

  async function openChat(id: number) {
    if (sending) return
    stopSpeech()
    setHistoryOpen(false); setLoading(true); setError('')
    try {
      const history = await getAssistantConversationMessages(id)
      setActiveId(id); setActiveChat(id); setMessages(history); setInput('')
    } catch (err) { setError(errorMessage(err)) }
    finally { setLoading(false) }
  }

  async function removeChat(id: number) {
    if (sending || !window.confirm('Diesen Chat und alle Nachrichten wirklich löschen?')) return
    setError('')
    try {
      await deleteAssistantConversation(id)
      setConversations(current => current.filter(c => c.id !== id))
      if (activeId === id) newChat()
    } catch (err) { setError(errorMessage(err)) }
  }

  async function renameChat(conversation: AssistantConversation) {
    const title = window.prompt('Name für diesen Chat:', conversation.title)?.trim()
    if (!title || title === conversation.title) return
    try {
      const updated = await renameAssistantConversation(conversation.id, title)
      setConversations(current => current.map(c => c.id === updated.id ? updated : c))
    } catch (err) { setError(errorMessage(err)) }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); void submit(input) }
  const title = activeId === null ? 'Neuer Chat' : conversations.find(c => c.id === activeId)?.title || 'Dein Chat'

  return <div className="ah-page ah-assistant-page ah-assistant-v0141">
    <div className="ah-chat-toolbar">
      <div className="ah-chat-heading"><span className="ah-chat-heading-icon"><Icon name="sparkle" size={19}/></span>
        <div><span className="ah-chat-label">ALLTAGSHELFER · KI-ASSISTENT</span><h1 title={title}>{title}</h1></div>
      </div>
      <div className="ah-chat-toolbar-actions">
        <button className="ah-icon-btn" type="button" onClick={newChat} title="Neuen Chat beginnen" aria-label="Neuen Chat beginnen" disabled={sending}><Icon name="plus" size={20}/></button>
        <button className="ah-history-button" type="button" onClick={() => setHistoryOpen(true)} aria-label="Alte Chats anzeigen"><Icon name="notes" size={18}/><span>Verlauf</span></button>
        <button className={'ah24-read-toggle' + (readReplies ? ' is-active' : '')}
          type="button" aria-pressed={readReplies} title="KI-Antworten vorlesen"
          disabled={!supportsSpeechOutput()}
          onClick={() => { setReadReplies(value => !value); stopSpeech() }}>
          <Icon name="volume-2" size={18}/><span>{readReplies ? 'Stimme an' : 'Stimme aus'}</span>
        </button>
      </div>
    </div>
    <AIModelControl compact />
    <section className="ah-chat-panel" aria-label="Unterhaltung mit Alltagshelfer">
      <div ref={logRef} className="ah-chat-log" aria-live="polite">
        {loading && <p className="ah-muted">Unterhaltung wird geladen ...</p>}
        {!loading && messages.length === 0 && !sending && <div className="ah-chat-welcome">
          <span className="ah-chat-emblem"><Icon name="sparkle" size={27}/></span>
          <h2>Was kann ich für dich tun?</h2>
          <p>Ein neuer Chat für deine Fragen, deine Termine und dein Homelab. Frühere Unterhaltungen findest du im Verlauf.</p>
          <div className="ah-prompt-chips">{prompts.map(x => <button type="button" key={x} onClick={() => void submit(x)}>{x}</button>)}</div>
        </div>}
        {messages.map(m => <div key={m.id} className={`ah-message ${m.role === 'user' ? 'is-me' : 'is-ai'}`}>
          <span className="ah-message-person">{m.role === 'user' ? 'Du' : 'Alltagshelfer'}</span>
          <div className="ah-message-bubble">{m.content}{m.actions?.map((a,i) => <p className="ah-action-result" key={i}>{a.message}</p>)}{m.confirmation?.status === 'pending' && <p className="ah-muted">Diese Aktion benötigt eine Bestätigung im Legacy-Modus.</p>}</div>
          {m.role === 'assistant' && supportsSpeechOutput() && <button type="button"
            className="ah24-listen-button" aria-label="Antwort vorlesen" onClick={() => { if (!speakGerman(m.content)) setError('Vorlesen wird auf diesem Gerät nicht unterstützt.') }}>
            <Icon name="volume-2" size={15}/> Vorlesen
          </button>}
        </div>)}
        {pendingText && <div className="ah-message is-me ah-pending"><span className="ah-message-person">Du</span><div className="ah-message-bubble">{pendingText}</div></div>}
        {sending && <div className="ah-message is-ai"><span className="ah-message-person">Alltagshelfer</span><div className="ah-message-bubble ah-typing">Antwort wird erstellt <span>···</span></div></div>}
      </div>
      {error && <p className="ah-notice ah-error ah-chat-error" role="alert">{error}</p>}
      {voicePanelOpen && <div className="ah24-chat-voice">
        <VoiceInput compact context="chat" disabled={sending || loading}
          onBegin={stopSpeech} onTranscript={text => {
            setInput(current => [current.trim(), text].filter(Boolean).join(' ').slice(0, 5000))
            setVoicePanelOpen(false)
          }}/>
      </div>}
      <form onSubmit={onSubmit} className="ah-chat-form">
        <button type="button" className={'ah-icon-btn ah24-chat-mic' + (voicePanelOpen ? ' is-active' : '')}
          aria-label="Spracheingabe öffnen" aria-expanded={voicePanelOpen} title="Mit Alltagshelfer sprechen"
          onClick={() => { stopSpeech(); setVoicePanelOpen(value => !value) }}><Icon name="microphone" size={20}/></button>
        <textarea aria-label="Nachricht an Alltagshelfer" rows={1} placeholder="Nachricht schreiben …" value={input} onChange={e => setInput(e.target.value)} onKeyDown={e => { if (e.key==='Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void submit(input) }}}/>
        <button className="ah-send-btn" type="submit" disabled={!input.trim() || sending || loading} aria-label="Senden"><Icon name="send" size={20}/></button>
      </form>
      <p className="ah-chat-disclaimer">Sprachtexte vor dem Senden prüfen · Antworten über dein gewähltes kostenloses KI-Modell</p>
    </section>
    {historyOpen && <div className="ah-chat-history-overlay" role="presentation" onClick={() => setHistoryOpen(false)}>
      <aside className="ah-chat-history" role="dialog" aria-label="Frühere Unterhaltungen" aria-modal="true" onClick={event => event.stopPropagation()}>
        <div className="ah-history-heading"><h2>Deine Chats</h2><button className="ah-icon-btn" type="button" aria-label="Verlauf schließen" onClick={() => setHistoryOpen(false)}>×</button></div>
        <button className="ah-history-new" type="button" onClick={newChat}><Icon name="plus" size={18}/> Neuer Chat</button>
        {conversations.length === 0 && <p className="ah-muted">Noch keine gespeicherten Unterhaltungen.</p>}
        <div className="ah-history-list">{conversations.map(c => <div className={`ah-history-item${activeId === c.id ? ' is-active' : ''}`} key={c.id}>
          <button type="button" className="ah-history-open" onClick={() => void openChat(c.id)}><b>{c.title}</b><small>{new Date(c.updated_at).toLocaleDateString('de-DE')} · {c.message_count} Nachrichten</small></button>
          <button type="button" className="ah-history-tool" onClick={() => void renameChat(c)} aria-label={`${c.title} umbenennen`} title="Umbenennen"><Icon name="notes" size={15}/></button>
          <button type="button" className="ah-history-tool" onClick={() => void removeChat(c.id)} aria-label={`${c.title} löschen`} title="Löschen"><Icon name="trash" size={15}/></button>
        </div>)}</div>
      </aside>
    </div>}
  </div>
}
