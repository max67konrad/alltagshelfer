import {
  useEffect,
  useMemo,
  useState,
} from 'react'

import {
  useNavigate,
  useParams,
} from 'react-router'

import {
  convertBusinessOpportunityToIdea,
  generateBusinessOpportunities,
  getBusinessAIOutputs,
  getBusinessOpportunities,
  getBusinessOpportunity,
  getBusinessProfile,
  getBusinessRadarRuns,
  runBusinessAIAnalysis,
  runBusinessRadar,
  updateBusinessOpportunity,
  updateBusinessProfile,
} from '../businessApi'

import type {
  BusinessAIMode,
  BusinessAIOutput,
  BusinessMarketScope,
  BusinessOpportunity,
  BusinessProfile,
  BusinessRadarRun,
  BusinessTechnicalLevel,
} from '../types'


const TYPE_OPTIONS = [
  ['saas', 'SaaS'],
  ['apps', 'Apps'],
  ['automation', 'Automatisierung'],
  ['ai', 'KI'],
  ['developer_tools', 'Developer Tools'],
  ['b2b', 'B2B'],
  ['consumer', 'Consumer'],
  ['ecommerce', 'E-Commerce'],
  ['services', 'Services'],
  ['physical', 'Physische Produkte'],
] as const

const GOAL_OPTIONS = [
  ['side_income', 'Nebenverdienst'],
  ['scalable', 'Skalierbar'],
  ['fast_revenue', 'Schnell validierbar'],
  ['long_term', 'Langfristiges Business'],
  ['automation', 'Wenig manueller Betrieb'],
] as const

const AI_MODES: {
  mode: BusinessAIMode
  label: string
  hint: string
}[] = [
  {
    mode: 'scalability',
    label: '📈 Skalierbarkeit vertiefen',
    hint: 'Technik, Vertrieb, Margen und Grenzen',
  },
  {
    mode: 'implementation',
    label: '⚙ Umsetzung planen',
    hint: 'MVP, Architektur und Weg zum ersten Testkunden',
  },
  {
    mode: 'validation',
    label: '🧪 Validierung',
    hint: 'Billige Tests vor großem Bauaufwand',
  },
  {
    mode: 'competition',
    label: '🔎 Konkurrenz-Check',
    hint: 'Aktuelle Websuche mit Quellen',
  },
]

const SCORE_ITEMS: {
  key: keyof BusinessOpportunity
  label: string
  negative?: boolean
}[] = [
  { key: 'difficulty_score', label: 'Schwierigkeit', negative: true },
  { key: 'effort_score', label: 'Umsetzungsaufwand', negative: true },
  { key: 'start_capital_score', label: 'Startkapital', negative: true },
  { key: 'scalability_score', label: 'Skalierbarkeit' },
  { key: 'market_potential_score', label: 'Marktpotenzial' },
  { key: 'monetization_score', label: 'Monetarisierung' },
  { key: 'competition_score', label: 'Wettbewerbsdruck', negative: true },
  { key: 'automation_score', label: 'Automatisierbarkeit' },
  { key: 'time_to_revenue_score', label: 'Time-to-Revenue' },
  { key: 'personal_fit_score', label: 'Persönlicher Fit' },
]

type OpportunityFilter =
  | 'active'
  | 'all'
  | 'new'
  | 'saved'
  | 'converted'
  | 'rejected'


function recommendationLabel(value: BusinessOpportunity['recommendation']): string {
  if (value === 'pursue') return 'Verfolgen'
  if (value === 'watch') return 'Beobachten'
  return 'Eher nicht'
}

function statusLabel(value: BusinessOpportunity['status']): string {
  if (value === 'new') return 'Neu'
  if (value === 'saved') return 'Gemerkt'
  if (value === 'converted') return 'Als Idee übernommen'
  return 'Verworfen'
}

function sourceLabel(value: string): string {
  return value === 'radar'
    ? '📡 Radar'
    : '✨ KI-Idee'
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat('de-DE', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

function toggleValue(
  values: string[],
  value: string,
): string[] {
  return values.includes(value)
    ? values.filter((item) => item !== value)
    : [...values, value]
}


export default function BusinessPage() {
  const navigate = useNavigate()
  const { opportunityId } = useParams()

  const [profile, setProfile] = useState<BusinessProfile | null>(null)
  const [opportunities, setOpportunities] = useState<BusinessOpportunity[]>([])
  const [radarRuns, setRadarRuns] = useState<BusinessRadarRun[]>([])
  const [selected, setSelected] = useState<BusinessOpportunity | null>(null)
  const [outputs, setOutputs] = useState<BusinessAIOutput[]>([])

  const [filter, setFilter] = useState<OpportunityFilter>('active')
  const [generatorFocus, setGeneratorFocus] = useState('')
  const [radarFocus, setRadarFocus] = useState('KI, Software und Automatisierung')

  const [preferredTypes, setPreferredTypes] = useState<string[]>([])
  const [goals, setGoals] = useState<string[]>([])
  const [budgetMax, setBudgetMax] = useState('')
  const [hoursPerWeek, setHoursPerWeek] = useState('')
  const [technicalLevel, setTechnicalLevel] = useState<BusinessTechnicalLevel>('high')
  const [marketScope, setMarketScope] = useState<BusinessMarketScope>('global')
  const [interests, setInterests] = useState('')
  const [avoidTopics, setAvoidTopics] = useState('')

  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [runningRadar, setRunningRadar] = useState(false)
  const [savingProfile, setSavingProfile] = useState(false)
  const [updatingStatus, setUpdatingStatus] = useState(false)
  const [converting, setConverting] = useState(false)
  const [runningMode, setRunningMode] = useState<BusinessAIMode | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)


  function applyProfile(value: BusinessProfile) {
    setProfile(value)
    setPreferredTypes(value.preferred_types)
    setGoals(value.goals)
    setBudgetMax(value.budget_max?.toString() ?? '')
    setHoursPerWeek(value.hours_per_week?.toString() ?? '')
    setTechnicalLevel(value.technical_level)
    setMarketScope(value.market_scope)
    setInterests(value.interests ?? '')
    setAvoidTopics(value.avoid_topics ?? '')
  }

  async function refreshOpportunities() {
    setOpportunities(await getBusinessOpportunities())
  }

  async function openOpportunity(id: number) {
    setError(null)
    try {
      const [opportunity, outputData] = await Promise.all([
        getBusinessOpportunity(id),
        getBusinessAIOutputs(id),
      ])
      setSelected(opportunity)
      setOutputs(outputData)
    } catch (err) {
      setSelected(null)
      setOutputs([])
      setError(
        err instanceof Error
          ? err.message
          : 'Businesschance konnte nicht geladen werden.',
      )
    }
  }

  useEffect(() => {
    async function load() {
      try {
        const [profileData, opportunityData, radarData] = await Promise.all([
          getBusinessProfile(),
          getBusinessOpportunities(),
          getBusinessRadarRuns(),
        ])
        applyProfile(profileData)
        setOpportunities(opportunityData)
        setRadarRuns(radarData)
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : 'Business-Bereich konnte nicht geladen werden.',
        )
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [])

  useEffect(() => {
    if (!opportunityId) {
      setSelected(null)
      setOutputs([])
      return
    }

    const id = Number(opportunityId)
    if (!Number.isInteger(id) || id < 1) {
      setError('Ungültige Business-ID.')
      return
    }
    void openOpportunity(id)
  }, [opportunityId])

  const visibleOpportunities = useMemo(
    () => opportunities.filter((item) => {
      if (filter === 'all') return true
      if (filter === 'active') return item.status !== 'rejected'
      return item.status === filter
    }),
    [filter, opportunities],
  )

  const topOpportunity = opportunities
    .filter((item) => item.status !== 'rejected')
    .sort((a, b) => b.total_score - a.total_score)[0]

  const savedCount = opportunities.filter((item) => item.status === 'saved').length
  const radarCount = opportunities.filter((item) => item.source === 'radar' && item.status !== 'rejected').length


  async function handleSaveProfile() {
    if (savingProfile) return
    setSavingProfile(true)
    setError(null)
    setNotice(null)
    try {
      const updated = await updateBusinessProfile({
        preferred_types: preferredTypes,
        goals,
        budget_max: budgetMax ? Number(budgetMax) : null,
        hours_per_week: hoursPerWeek ? Number(hoursPerWeek) : null,
        technical_level: technicalLevel,
        market_scope: marketScope,
        interests: interests.trim() || null,
        avoid_topics: avoidTopics.trim() || null,
      })
      applyProfile(updated)
      setNotice('Business-Profil gespeichert.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Profil konnte nicht gespeichert werden.')
    } finally {
      setSavingProfile(false)
    }
  }

  async function handleGenerate() {
    if (generating) return
    setGenerating(true)
    setError(null)
    setNotice(null)
    try {
      const created = await generateBusinessOpportunities(generatorFocus, 4)
      await refreshOpportunities()
      setNotice(`${created.length} neue Businesschancen erstellt. Noch ohne aktuelle Marktprüfung.`)
      if (created[0]) navigate(`/business/${created[0].id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Businessideen konnten nicht erstellt werden.')
    } finally {
      setGenerating(false)
    }
  }

  async function handleRadar() {
    if (runningRadar || !radarFocus.trim()) return
    setRunningRadar(true)
    setError(null)
    setNotice(null)
    try {
      const response = await runBusinessRadar(radarFocus.trim(), 4)
      setRadarRuns((current) => [response.run, ...current.filter((item) => item.id !== response.run.id)])
      await refreshOpportunities()
      setNotice(`Opportunity Radar fertig: ${response.opportunities.length} Chancen aus aktuellen Web-Signalen.`)
      if (response.opportunities[0]) navigate(`/business/${response.opportunities[0].id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Opportunity Radar ist fehlgeschlagen.')
    } finally {
      setRunningRadar(false)
    }
  }

  async function handleStatus(status: BusinessOpportunity['status']) {
    if (!selected || updatingStatus) return
    setUpdatingStatus(true)
    setError(null)
    try {
      const updated = await updateBusinessOpportunity(selected.id, status)
      setSelected(updated)
      setOpportunities((current) => current.map((item) => item.id === updated.id ? updated : item))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Status konnte nicht gespeichert werden.')
    } finally {
      setUpdatingStatus(false)
    }
  }

  async function handleConvert() {
    if (!selected || converting) return
    if (selected.linked_idea_id) {
      navigate(`/ideas/${selected.linked_idea_id}`)
      return
    }
    setConverting(true)
    setError(null)
    try {
      const idea = await convertBusinessOpportunityToIdea(selected.id)
      await refreshOpportunities()
      navigate(`/ideas/${idea.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Chance konnte nicht als Idee übernommen werden.')
    } finally {
      setConverting(false)
    }
  }

  async function handleAnalysis(mode: BusinessAIMode) {
    if (!selected || runningMode) return
    setRunningMode(mode)
    setError(null)
    setNotice(null)
    try {
      const output = await runBusinessAIAnalysis(selected.id, mode)
      setOutputs((current) => [output, ...current])
      setNotice('Analyse gespeichert.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Business-Analyse ist fehlgeschlagen.')
    } finally {
      setRunningMode(null)
    }
  }


  return (
    <div className="business-page">
      <div className="page-heading">
        <div>
          <span className="eyebrow">BUSINESS ASSISTANT</span>
          <h1>Business</h1>
          <p>Chancen entdecken, kritisch bewerten, mit aktuellen Signalen prüfen und nur die guten weiterverfolgen.</p>
        </div>
        <div className="business-heading-score">
          <span>Beste Chance</span>
          <strong>{loading || !topOpportunity ? '–' : `${topOpportunity.total_score}/10`}</strong>
        </div>
      </div>

      {error && <div className="banner error">{error}</div>}
      {notice && <div className="banner notice">{notice}</div>}

      <div className="business-summary-grid">
        <div className="business-summary-card">
          <span>Chancen</span><strong>{loading ? '–' : opportunities.length}</strong><small>insgesamt bewertet</small>
        </div>
        <div className="business-summary-card">
          <span>Gemerkt</span><strong>{loading ? '–' : savedCount}</strong><small>für später / Validierung</small>
        </div>
        <div className="business-summary-card">
          <span>Radar</span><strong>{loading ? '–' : radarCount}</strong><small>aus Web-Signalen</small>
        </div>
        <div className="business-summary-card">
          <span>Radar-Läufe</span><strong>{loading ? '–' : radarRuns.length}</strong><small>gespeicherte Scans</small>
        </div>
      </div>

      <section className="business-lab">
        <div className="business-lab-card">
          <span className="eyebrow">IDEEN ENTDECKEN</span>
          <h2>KI-Ideenlabor</h2>
          <p>Erzeugt Chancen passend zu deinem Profil. Marktannahmen sind hier bewusst nur Hypothesen.</p>
          <textarea
            value={generatorFocus}
            onChange={(event) => setGeneratorFocus(event.target.value)}
            rows={3}
            placeholder="Optionaler Fokus, z. B. B2B SaaS für kleine IT-Dienstleister"
          />
          <button type="button" className="primary" disabled={generating} onClick={() => void handleGenerate()}>
            {generating ? 'KI bewertet Chancen ...' : '✨ 4 Businessideen generieren'}
          </button>
        </div>

        <div className="business-lab-card radar">
          <span className="eyebrow">AKTUELLE SIGNALE</span>
          <h2>Opportunity Radar</h2>
          <p>Durchsucht das Web und leitet aus aktuellen Signalen konkrete, zum Profil passende Chancen ab.</p>
          <textarea
            value={radarFocus}
            onChange={(event) => setRadarFocus(event.target.value)}
            rows={3}
            placeholder="z. B. KI-Tools für KMU in Deutschland"
          />
          <button type="button" className="secondary" disabled={runningRadar || !radarFocus.trim()} onClick={() => void handleRadar()}>
            {runningRadar ? '📡 Radar scannt ...' : '📡 Opportunity Radar starten'}
          </button>
        </div>
      </section>

      <details className="business-profile-card">
        <summary>
          <div><span className="eyebrow">PERSONALISIERUNG</span><strong>Dein Business-Profil</strong></div>
          <span>{profile ? `${profile.hours_per_week ?? '–'} h/Woche · max. ${profile.budget_max ?? '–'} €` : 'laden ...'}</span>
        </summary>
        <div className="business-profile-body">
          <div className="business-profile-columns">
            <div>
              <label className="organization-label">Welche Arten interessieren dich?</label>
              <div className="business-check-grid">
                {TYPE_OPTIONS.map(([value, label]) => (
                  <label key={value} className="business-check">
                    <input
                      type="checkbox"
                      checked={preferredTypes.includes(value)}
                      onChange={() => setPreferredTypes(toggleValue(preferredTypes, value))}
                    />
                    {label}
                  </label>
                ))}
              </div>
            </div>
            <div>
              <label className="organization-label">Ziele</label>
              <div className="business-check-grid">
                {GOAL_OPTIONS.map(([value, label]) => (
                  <label key={value} className="business-check">
                    <input
                      type="checkbox"
                      checked={goals.includes(value)}
                      onChange={() => setGoals(toggleValue(goals, value))}
                    />
                    {label}
                  </label>
                ))}
              </div>
            </div>
          </div>

          <div className="business-profile-fields">
            <label><span>Max. Startbudget (€)</span><input type="number" min="0" value={budgetMax} onChange={(event) => setBudgetMax(event.target.value)} /></label>
            <label><span>Zeit pro Woche</span><input type="number" min="1" max="168" value={hoursPerWeek} onChange={(event) => setHoursPerWeek(event.target.value)} /></label>
            <label><span>Technisches Niveau</span><select value={technicalLevel} onChange={(event) => setTechnicalLevel(event.target.value as BusinessTechnicalLevel)}><option value="low">Niedrig</option><option value="medium">Mittel</option><option value="high">Hoch</option></select></label>
            <label><span>Marktfokus</span><select value={marketScope} onChange={(event) => setMarketScope(event.target.value as BusinessMarketScope)}><option value="germany">Deutschland</option><option value="europe">Europa</option><option value="global">Global</option></select></label>
          </div>

          <label className="business-wide-field"><span>Interessen / Stärken / Themen</span><textarea rows={3} value={interests} onChange={(event) => setInterests(event.target.value)} /></label>
          <label className="business-wide-field"><span>Was soll die KI vermeiden?</span><textarea rows={2} value={avoidTopics} onChange={(event) => setAvoidTopics(event.target.value)} placeholder="z. B. hoher Kapitalbedarf, Hardwareproduktion ..." /></label>

          <button type="button" className="primary" disabled={savingProfile} onClick={() => void handleSaveProfile()}>
            {savingProfile ? 'Speichere ...' : 'Profil speichern'}
          </button>
        </div>
      </details>

      <div className="business-workbench">
        <aside className="business-opportunity-list">
          <div className="business-filter-row">
            {([
              ['active', 'Aktiv'],
              ['saved', 'Gemerkt'],
              ['new', 'Neu'],
              ['converted', 'Übernommen'],
              ['rejected', 'Verworfen'],
              ['all', 'Alle'],
            ] as [OpportunityFilter, string][]).map(([value, label]) => (
              <button key={value} type="button" className={filter === value ? 'filter-chip active' : 'filter-chip'} onClick={() => setFilter(value)}>{label}</button>
            ))}
          </div>

          <div className="business-opportunity-scroll">
            {visibleOpportunities.map((item) => (
              <button
                key={item.id}
                type="button"
                className={selected?.id === item.id ? 'business-opportunity-card active' : 'business-opportunity-card'}
                onClick={() => navigate(`/business/${item.id}`)}
              >
                <div className="business-opportunity-topline">
                  <span>{sourceLabel(item.source)}</span>
                  <strong>{item.total_score}/10</strong>
                </div>
                <h3>{item.title}</h3>
                <p>{item.tagline}</p>
                <div className="business-opportunity-meta">
                  <span>{recommendationLabel(item.recommendation)}</span>
                  <span>{statusLabel(item.status)}</span>
                </div>
              </button>
            ))}

            {!loading && visibleOpportunities.length === 0 && (
              <div className="dashboard-empty">Noch keine Chancen in diesem Filter.</div>
            )}
          </div>
        </aside>

        <main className="business-detail">
          {!selected && (
            <div className="business-empty-state">
              <span>💼</span>
              <h2>Wähle eine Businesschance</h2>
              <p>Oder starte oben das Ideenlabor bzw. den Opportunity Radar.</p>
            </div>
          )}

          {selected && (
            <>
              <section className="business-detail-hero">
                <div>
                  <span className="eyebrow">{sourceLabel(selected.source)} · CHANCE #{selected.id}</span>
                  <h2>{selected.title}</h2>
                  <p>{selected.tagline}</p>
                </div>
                <div className="business-total-score">
                  <strong>{selected.total_score}</strong>
                  <span>/ 10</span>
                </div>
              </section>

              <div className="business-recommendation-row">
                <div className={`business-recommendation ${selected.recommendation}`}>
                  <strong>{recommendationLabel(selected.recommendation)}</strong>
                  <p>{selected.recommendation_reason}</p>
                </div>
                <div className="business-detail-actions">
                  {!selected.linked_idea_id && (
                    <>
                      <button type="button" className="secondary" disabled={updatingStatus} onClick={() => void handleStatus(selected.status === 'saved' ? 'new' : 'saved')}>
                        {selected.status === 'saved' ? '☆ Nicht mehr merken' : '⭐ Merken'}
                      </button>
                      <button type="button" className="secondary" disabled={updatingStatus} onClick={() => void handleStatus('rejected')}>✕ Verwerfen</button>
                    </>
                  )}
                  <button type="button" className="primary" disabled={converting} onClick={() => void handleConvert()}>
                    {selected.linked_idea_id ? '💡 Zugehörige Idee öffnen' : converting ? 'Übernehme ...' : '💡 Als Idee übernehmen'}
                  </button>
                </div>
              </div>

              <section className="business-score-section">
                <div className="business-section-heading">
                  <div><span className="eyebrow">BEWERTUNG</span><h3>10 Dimensionen</h3></div>
                  <small>Bei Schwierigkeit, Aufwand, Kapital und Wettbewerb ist ein hoher Wert ungünstig.</small>
                </div>
                <div className="business-score-grid">
                  {SCORE_ITEMS.map((item) => {
                    const score = Number(selected[item.key])
                    return (
                      <div key={String(item.key)} className={item.negative ? 'business-score-card negative' : 'business-score-card'}>
                        <div><span>{item.label}</span><strong>{score}/10</strong></div>
                        <div className="business-score-track"><span style={{ width: `${score * 10}%` }} /></div>
                      </div>
                    )
                  })}
                </div>
              </section>

              <section className="business-core-grid">
                <Info title="Problem" content={selected.problem} />
                <Info title="Lösung" content={selected.solution} />
                <Info title="Zielkunde" content={selected.target_customer} />
                <Info title="Monetarisierung" content={selected.monetization} />
                <Info title="Differenzierung" content={selected.differentiation} />
                <Info title="Technischer Ansatz" content={selected.technical_approach} />
                <Info title="Kleiner MVP" content={selected.mvp} />
                <Info title="Validierung vor dem Bauen" content={selected.validation_steps} />
                <Info title="Stärken" content={selected.strengths} />
                <Info title="Risiken" content={selected.risks} />
              </section>

              <details className="business-evidence-card" open={selected.source === 'radar'}>
                <summary>
                  <div><span className="eyebrow">EVIDENZ</span><strong>{selected.source === 'radar' ? 'Aktuelle Web-Signale' : 'Marktannahmen'}</strong></div>
                  <span>{selected.radar_sources.length ? `${selected.radar_sources.length} Quellen` : selected.evidence_level}</span>
                </summary>
                <div className="business-evidence-body">
                  <p>{selected.evidence_summary || 'Keine zusätzliche Evidenz gespeichert.'}</p>
                  {selected.radar_sources.length > 0 && (
                    <div className="business-source-list">
                      {selected.radar_sources.map((source, index) => (
                        <a key={source.id} href={source.url} target="_blank" rel="noreferrer">
                          <strong>[{index + 1}] {source.title}</strong>
                          {source.snippet && <span>{source.snippet}</span>}
                        </a>
                      ))}
                    </div>
                  )}
                </div>
              </details>

              <section className="business-deep-section">
                <div className="business-section-heading">
                  <div><span className="eyebrow">VERTIEFEN</span><h3>Nur bei interessanten Chancen</h3></div>
                  <small>Diese Analysen werden dauerhaft gespeichert.</small>
                </div>
                <div className="business-analysis-actions">
                  {AI_MODES.map((item) => (
                    <button key={item.mode} type="button" className="secondary" disabled={runningMode !== null} onClick={() => void handleAnalysis(item.mode)}>
                      <strong>{runningMode === item.mode ? 'KI arbeitet ...' : item.label}</strong>
                      <span>{item.hint}</span>
                    </button>
                  ))}
                </div>

                <div className="business-output-list">
                  {outputs.map((output) => (
                    <details key={output.id} className="business-output-card">
                      <summary>
                        <strong>{AI_MODES.find((item) => item.mode === output.mode)?.label ?? output.mode}</strong>
                        <span>{formatDate(output.created_at)}</span>
                      </summary>
                      <div className="business-output-body">
                        <p>{output.content}</p>
                        {output.sources.length > 0 && (
                          <div className="business-source-list compact">
                            {output.sources.map((source, index) => (
                              <a key={source.id} href={source.url} target="_blank" rel="noreferrer">
                                <strong>[{index + 1}] {source.title}</strong>
                                {source.snippet && <span>{source.snippet}</span>}
                              </a>
                            ))}
                          </div>
                        )}
                      </div>
                    </details>
                  ))}
                  {outputs.length === 0 && <div className="dashboard-empty">Noch keine Vertiefung gestartet.</div>}
                </div>
              </section>
            </>
          )}
        </main>
      </div>

      {radarRuns[0] && (
        <details className="business-last-radar">
          <summary><strong>Letzter Radar-Lauf</strong><span>{formatDate(radarRuns[0].created_at)}</span></summary>
          <div><p>{radarRuns[0].summary}</p><small>Fokus: {radarRuns[0].focus || radarRuns[0].query}</small></div>
        </details>
      )}
    </div>
  )
}


function Info({
  title,
  content,
}: {
  title: string
  content: string
}) {
  return (
    <article className="business-info-card">
      <span className="eyebrow">{title.toUpperCase()}</span>
      <p>{content}</p>
    </article>
  )
}
