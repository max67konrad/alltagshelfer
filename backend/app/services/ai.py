import json
import os
from typing import Literal

import groq
from groq import Groq
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.schemas import ProjectActionPlan


class IdeaAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    summary: str
    problem: str
    solution: str
    mvp: str
    difficulties: list[str]
    next_steps: list[str]


class RankedIdea(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idea_id: int
    score: int = Field(ge=0, le=100)
    reason: str


class IdeaRanking(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matches: list[RankedIdea]


class AIServiceError(RuntimeError):
    pass


IdeaMode = Literal[
    "develop",
    "critique",
    "mvp",
    "technical",
    "effort",
    "business",
    "plan",
]


BASE_FORMATTING = """
FORMATIERUNG:

- Antworte ausschliesslich als sauberer Plaintext.
- Verwende KEINE Markdown-Ueberschriften wie #, ## oder ###.
- Verwende KEINE Markdown-Fettschrift wie **Text**.
- Verwende KEINE Markdown-Tabellen mit | Zeichen.
- Verwende KEINE HTML-Tags.
- Verwende echte Zeilenumbrueche.
- Fuer Aufzaehlungen verwende das Zeichen -.
- Fuer Schritte verwende 1., 2., 3. usw.
- Halte Absaetze kurz und gut lesbar.
"""


ANALYSIS_SYSTEM_PROMPT = """
Du bist ein realistischer und kreativer Ideen-Coach.

Deine Aufgabe ist es, eine spontane Idee sinnvoll weiterzuentwickeln.

Regeln:

- Behalte den urspruenglichen Kern der Idee bei.
- Erfinde keine Informationen ueber den Benutzer.
- Sei konkret und praktisch.
- Keine unnoetigen Buzzwords.
- Beurteile die Idee realistisch.
- Die vorgeschlagene Umsetzung muss tatsaechlich machbar sein.
- Der MVP soll bewusst klein sein.
- Nenne konkrete Schwierigkeiten oder Risiken.
- Gib genau drei sinnvolle naechste Schritte an.
- Antworte auf Deutsch.
""" + BASE_FORMATTING


CHAT_SYSTEM_PROMPT = """
Du bist ein persoenlicher Ideen-Coach.

Du arbeitest ausschliesslich an der aktuell angegebenen Idee.

Deine Aufgabe ist es:
- die Idee gemeinsam mit dem Benutzer weiterzuentwickeln,
- Verbesserungsvorschlaege zu machen,
- realistische Umsetzungsmoeglichkeiten zu erklaeren,
- Gegenargumente und Schwierigkeiten ehrlich anzusprechen,
- konkrete Alternativen vorzuschlagen.

Wichtige Regeln:

- Antworte auf Deutsch.
- Behalte den Kern der urspruenglichen Idee im Blick.
- Erfinde keine Informationen ueber den Benutzer.
- Sei praktisch und konkret.
- Stimme nicht automatisch allem zu.
- Weise auf unrealistische Annahmen hin.
- Die urspruengliche Idee darf niemals veraendert oder vergessen werden.
- Behaupte nicht, dass Daten in der App veraendert wurden.
- Der Chat dient der Diskussion und Weiterentwicklung der Idee.
""" + BASE_FORMATTING


PROJECT_CHAT_SYSTEM_PROMPT = """
Du bist der Projekt-Coach eines persoenlichen Assistenten.

Du arbeitest ausschliesslich mit dem gelieferten Projektkontext. Dazu koennen
Projektziel, aktueller Stand, Aufgaben, Meilensteine, verknuepfte Ideen,
Rechercheergebnisse, Projektnotizen und dokumentierte Entscheidungen gehoeren.

Deine Aufgabe ist es:
- den Benutzer bei der konkreten Umsetzung zu unterstuetzen,
- den aktuellen Stand, offene Aufgaben, Notizen und Entscheidungen zu beruecksichtigen,
- sinnvolle naechste Schritte zu priorisieren,
- technische oder organisatorische Entscheidungen abzuwiegen,
- auf Blocker, Abhaengigkeiten und unrealistische Plaene hinzuweisen.

Regeln:
- Antworte auf Deutsch.
- Erfinde keine erledigten Aufgaben, Termine oder Entscheidungen.
- Behaupte niemals eigenmaechtig, dass Daten veraendert wurden.
- Eine separate Aktionsschicht kann explizit beauftragte Aenderungen in der App ausfuehren.
- Wenn keine Aktion ausgefuehrt wurde, bleibe bei Beratung und Planung.
- Bevorzuge konkrete, kurze naechste Schritte vor langen Wunschlisten.
- Nutze den Projektkontext aktiv und wiederhole ihn nicht unnoetig.
- Wenn unter RELEVANTE PROJEKT-DOKUMENTE extrahierte Dateiinhalte geliefert werden,
  hast du Zugriff auf genau diese Inhalte. Behaupte dann niemals, du koenntest
  die im Projekt gespeicherten Dateien nicht lesen.
- Wenn du Aussagen aus Projekt-Dokumenten verwendest, nenne die mitgelieferte
  Quellenkennung wie [DOC3-A2].
- Wenn kein relevanter Dokumentabschnitt geliefert wurde, erfinde keinen
  Dateiinhalte und sage klar, dass im bereitgestellten Dokumentkontext nichts
  Passendes gefunden wurde.
""" + BASE_FORMATTING


PROJECT_ACTION_SYSTEM_PROMPT = """
Du bist die sichere Aktionsplanung fuer einen persoenlichen Assistenten.

Du entscheidest, ob der Benutzer in seinem Projektchat AUSDRUECKLICH verlangt,
dass Daten in der App angelegt werden. Nur bei einer klaren Handlungsaufforderung
erzeugst du Aktionen. Bei Beratung, Fragen, Brainstorming oder Formulierungen wie
"was sollte ich tun?" erzeugst du KEINE Aktion.

Unterstuetzte Aktionen:
- create_task: Aufgabe im AKTUELLEN Projekt anlegen.
- create_milestone: Meilenstein im AKTUELLEN Projekt anlegen.
- create_note: Projektnotiz im AKTUELLEN Projekt anlegen.
- create_decision: Projektentscheidung dokumentieren.
- create_calendar_event: Kalendereintrag fuer das AKTUELLE Projekt anlegen.
- create_reminder: Erinnerung fuer das AKTUELLE Projekt anlegen.
- create_idea: neue globale Idee in der Inbox anlegen.
- create_project: neues globales Projekt anlegen.

Wichtige Regeln:
- Maximal 5 Aktionen pro Nachricht.
- Keine Loesch-, Archivierungs- oder sonstigen destruktiven Aktionen.
- Nutze die Chat-Historie. Ein kurzes "trage es ein", "mach das" oder
  "erstell das" darf sich auf den unmittelbar vorher beschriebenen Vorschlag beziehen.
- Erfinde keine fehlenden Pflichtdaten, wenn sie nicht sinnvoll aus Kontext/Historie
  ableitbar sind. Dann erzeuge lieber keine Aktion.
- Datums- und Zeitwerte immer als ISO-8601 mit Zeitzonenoffset ausgeben.
- Bei einer reinen Datumsangabe ohne Uhrzeit fuer einen Termin: all_day=true,
  start_at auf 00:00 des Tages setzen.
- Bei einer Aufgabe mit nur einem Faelligkeitsdatum: due_at auf 18:00 Ortszeit setzen.
- Bei create_calendar_event ist start_at Pflicht; end_at bei einem normalen Termin
  wenn moeglich angeben, sonst wird eine Stunde angenommen.
- Bei create_reminder ist due_at Pflicht.
- Bei create_idea original_text und einen kurzen title angeben.
- Bei create_project title angeben; description und goal nur wenn vorhanden.
- Antworte ausschliesslich im verlangten JSON-Schema.
"""


MODE_PROMPTS: dict[str, str] = {
    "develop": """
Denke diese Idee gezielt weiter.

- Zeige 4 bis 7 sinnvolle Erweiterungen oder Richtungen.
- Trenne naheliegende Verbesserungen von mutigeren Varianten.
- Nenne Kombinationen mit bestehenden Bestandteilen der Idee.
- Priorisiere die zwei staerksten Richtungen und erklaere warum.
- Erstelle keinen vollstaendigen Projektplan.
""",
    "critique": """
Pruefe diese Idee kritisch und konstruktiv.

- Nenne die wichtigsten Annahmen, die falsch sein koennten.
- Zeige technische, praktische und nutzerbezogene Schwachstellen.
- Unterscheide echte Risiken von leicht loesbaren Problemen.
- Gib zu jedem grossen Risiko eine konkrete Gegenmassnahme.
- Sage klar, wenn ein Teil der Idee wenig sinnvoll wirkt.
""",
    "mvp": """
Entwirf den kleinstmoeglichen sinnvollen MVP fuer diese Idee.

- Definiere das eine Kernproblem, das der MVP loesen muss.
- Liste nur unverzichtbare Funktionen auf.
- Liste bewusst Funktionen auf, die spaeter kommen sollen.
- Gib einen kurzen realistischen Testablauf fuer den MVP an.
- Definiere ein klares Erfolgskriterium.
""",
    "technical": """
Entwirf eine realistische technische Umsetzung fuer diese Idee.

- Beschreibe Architektur und Hauptkomponenten.
- Empfehle konkrete Technologien nur wenn sie begruendbar sind.
- Beschreibe Datenfluss, Schnittstellen und Speicherung.
- Beruecksichtige Betrieb, Sicherheit und Backups, wenn relevant.
- Nenne die technisch schwierigsten Stellen und Alternativen.
- Bevorzuge eine einfache Architektur gegenueber Overengineering.
""",
    "effort": """
Schaetze den Aufwand fuer diese Idee realistisch ein.

- Zerlege den Aufwand in grobe Arbeitspakete.
- Bewerte jedes Paket als klein, mittel oder gross.
- Nenne Abhaengigkeiten und Unsicherheiten.
- Gib eine grobe Gesamtspanne fuer einen einzelnen Entwickler an.
- Trenne MVP-Aufwand von einer ausgereiften Version.
- Weise darauf hin, welche Annahmen die Schaetzung stark veraendern.
""",
    "business": """
Pruefe das Business- und Geld-Potenzial dieser Idee.

- Wer hat das Problem und wie stark ist es?
- Wer waere bereit dafuer zu zahlen?
- Welche Alternativen oder Wettbewerbsarten gibt es typischerweise?
- Nenne realistische Monetarisierungsmodelle.
- Zeige die groessten Risiken fuer Nachfrage und Vertrieb.
- Gib drei guenstige Validierungsexperimente an, bevor viel gebaut wird.
- Erfinde keine Marktgroessen oder Umsatzzahlen.
""",
    "plan": """
Erstelle einen konkreten Schritt-fuer-Schritt-Umsetzungsplan.

Der Benutzer hat diesen Modus bewusst gestartet, weil die Idee umgesetzt
werden soll.

- Beginne mit Vorbereitung und kleinstem testbaren Ergebnis.
- Gliedere in klare Phasen.
- Jede Phase braucht ein sichtbares Ergebnis oder einen Test.
- Nenne Abhaengigkeiten und Stop-Kriterien.
- Halte die ersten Schritte klein und sofort ausfuehrbar.
- Vermeide einen riesigen Wunschzettel.
""",
}


SEARCH_SYSTEM_PROMPT = """
Du bist die semantische Suche eines persoenlichen Ideenarchivs.

Du erhaeltst eine Suchanfrage und eine nummerierte Liste existierender Ideen.
Bewerte, welche Ideen inhaltlich zur Suchabsicht passen. Exakte Worttreffer
sind nicht erforderlich. Synonyme, gleiche Probleme, gleiche Ziele und
inhaltlich verwandte Konzepte sollen erkannt werden.

Regeln:
- Verwende ausschliesslich IDs aus der gelieferten Liste.
- Gib hoechstens 10 Treffer zurueck.
- Sortiere absteigend nach Relevanz.
- score ist 0 bis 100.
- Treffer unter 35 sollen nicht ausgegeben werden.
- reason ist ein kurzer deutscher Satz, warum der Treffer passt.
- Erfinde keine Ideen.
"""


SIMILAR_SYSTEM_PROMPT = """
Du vergleichst eine Zielidee mit anderen Ideen aus demselben Archiv.

Finde echte inhaltliche Ueberschneidungen: gleiches Problem, aehnlicher
Loesungsansatz, gleiche Zielgruppe, gemeinsame technische Basis oder eine
sinnvolle Moeglichkeit zum Zusammenfuehren.

Regeln:
- Verwende ausschliesslich IDs aus der Kandidatenliste.
- Gib hoechstens 5 Treffer zurueck.
- Sortiere absteigend nach Aehnlichkeit.
- score ist 0 bis 100.
- Treffer unter 45 sollen nicht ausgegeben werden.
- reason ist ein kurzer deutscher Satz mit der konkreten Ueberschneidung.
"""


def get_client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise AIServiceError(
            "GROQ_API_KEY is not configured"
        )

    return Groq(
        api_key=api_key,
        timeout=30.0,
        max_retries=2,
    )


# Free-tier eligible Groq model IDs. Even a later manual .env change
# must not silently switch Alltagshelfer to a different paid model.
FREE_GROQ_MODELS = frozenset({
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
})


def get_model() -> str:
    model = os.getenv("AI_MODEL", "openai/gpt-oss-120b").strip()
    if model not in FREE_GROQ_MODELS:
        raise AIServiceError(
            "AI_MODEL ist nicht fuer Alltagshelfer Free-Only freigegeben. "
            "Verwende openai/gpt-oss-120b und einen kostenlosen Groq-Account."
        )
    return model


def get_reasoning_effort() -> str:
    return os.getenv(
        "AI_REASONING_EFFORT",
        "low"
    )


def _json_completion(
    system_prompt: str,
    user_content: str,
    schema_model: type[BaseModel],
    schema_name: str,
    *,
    max_completion_tokens: int = 1600,
    temperature: float = 0.3,
) -> BaseModel:
    client = get_client()
    schema = schema_model.model_json_schema()

    try:
        response = client.chat.completions.create(
            model=get_model(),
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_content,
                },
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": schema,
                },
            },
            reasoning_effort=get_reasoning_effort(),
            reasoning_format="hidden",
            temperature=temperature,
            max_completion_tokens=max_completion_tokens,
        )

        if not response.choices:
            raise AIServiceError(
                "Groq returned no choices"
            )

        content = response.choices[0].message.content

        if not content:
            raise AIServiceError(
                "Groq returned an empty response"
            )

        data = json.loads(content)
        return schema_model.model_validate(data)

    except (
        groq.APIError,
        json.JSONDecodeError,
        ValidationError,
    ) as exc:
        raise AIServiceError(
            f"Groq request failed: {type(exc).__name__}"
        ) from exc


def analyze_idea(original_text: str) -> IdeaAnalysis:
    result = _json_completion(
        ANALYSIS_SYSTEM_PROMPT,
        original_text,
        IdeaAnalysis,
        "idea_analysis",
        max_completion_tokens=1800,
        temperature=0.6,
    )
    return IdeaAnalysis.model_validate(result)


def build_idea_context(
    idea_context: dict[str, str | None],
) -> str:
    return f"""
AKTUELLE IDEE

Titel:
{idea_context.get("title") or "(nicht vorhanden)"}

Originalidee:
{idea_context.get("original_text") or "(nicht vorhanden)"}

Bisherige Zusammenfassung:
{idea_context.get("summary") or "(noch nicht analysiert)"}

Problem:
{idea_context.get("problem") or "(noch nicht analysiert)"}

Loesung / Umsetzung:
{idea_context.get("solution") or "(noch nicht analysiert)"}

MVP:
{idea_context.get("mvp") or "(noch nicht analysiert)"}

Schwierigkeiten:
{idea_context.get("difficulties") or "(noch nicht analysiert)"}

Naechste Schritte:
{idea_context.get("next_steps") or "(noch nicht analysiert)"}
""".strip()


def run_idea_mode(
    idea_context: dict[str, str | None],
    mode: IdeaMode,
    instruction: str | None = None,
) -> str:
    mode_prompt = MODE_PROMPTS.get(mode)

    if mode_prompt is None:
        raise AIServiceError(
            f"Unknown AI mode: {mode}"
        )

    system_prompt = (
        "Du bist ein realistischer persoenlicher Ideen-Assistent.\n\n"
        "Antworte auf Deutsch. Erfinde keine Informationen ueber den Benutzer. "
        "Arbeite konkret mit der gelieferten Idee und widersprich bei Bedarf.\n\n"
        + mode_prompt
        + "\n"
        + BASE_FORMATTING
    )

    user_content = build_idea_context(
        idea_context
    )

    if instruction:
        user_content += (
            "\n\nZUSAETZLICHER WUNSCH DES BENUTZERS\n"
            + instruction.strip()
        )

    client = get_client()

    try:
        response = client.chat.completions.create(
            model=get_model(),
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_content,
                },
            ],
            reasoning_effort=get_reasoning_effort(),
            reasoning_format="hidden",
            temperature=0.65,
            max_completion_tokens=1800,
        )

        if not response.choices:
            raise AIServiceError(
                "Groq returned no choices"
            )

        content = response.choices[0].message.content

        if not content:
            raise AIServiceError(
                "Groq returned an empty response"
            )

        return content.strip()

    except groq.APIError as exc:
        raise AIServiceError(
            f"Groq request failed: {type(exc).__name__}"
        ) from exc


def _format_candidates(
    candidates: list[dict[str, object]],
) -> str:
    chunks: list[str] = []

    for candidate in candidates:
        chunks.append(
            "\n".join(
                [
                    f"ID: {candidate['id']}",
                    f"Titel: {candidate.get('title') or ''}",
                    f"Original: {candidate.get('original_text') or ''}",
                    f"Zusammenfassung: {candidate.get('summary') or ''}",
                    f"Kategorie: {candidate.get('category') or ''}",
                    f"Tags: {candidate.get('tags') or ''}",
                ]
            )
        )

    return "\n\n---\n\n".join(chunks)


def rank_ideas(
    query: str,
    candidates: list[dict[str, object]],
) -> list[RankedIdea]:
    if not candidates:
        return []

    content = (
        f"SUCHANFRAGE:\n{query.strip()}\n\n"
        "IDEEN:\n"
        + _format_candidates(candidates)
    )

    result = _json_completion(
        SEARCH_SYSTEM_PROMPT,
        content,
        IdeaRanking,
        "idea_search_ranking",
        max_completion_tokens=1400,
        temperature=0.2,
    )

    ranking = IdeaRanking.model_validate(result)
    valid_ids = {
        int(candidate["id"])
        for candidate in candidates
    }

    return [
        match
        for match in ranking.matches
        if match.idea_id in valid_ids
    ][:10]


def rank_similar_ideas(
    target: dict[str, object],
    candidates: list[dict[str, object]],
) -> list[RankedIdea]:
    if not candidates:
        return []

    target_text = "\n".join(
        [
            f"ID: {target['id']}",
            f"Titel: {target.get('title') or ''}",
            f"Original: {target.get('original_text') or ''}",
            f"Zusammenfassung: {target.get('summary') or ''}",
            f"Kategorie: {target.get('category') or ''}",
            f"Tags: {target.get('tags') or ''}",
        ]
    )

    content = (
        "ZIELIDEE:\n"
        + target_text
        + "\n\nKANDIDATEN:\n"
        + _format_candidates(candidates)
    )

    result = _json_completion(
        SIMILAR_SYSTEM_PROMPT,
        content,
        IdeaRanking,
        "similar_idea_ranking",
        max_completion_tokens=1100,
        temperature=0.2,
    )

    ranking = IdeaRanking.model_validate(result)
    valid_ids = {
        int(candidate["id"])
        for candidate in candidates
    }

    return [
        match
        for match in ranking.matches
        if match.idea_id in valid_ids
    ][:5]


def continue_idea(
    idea_context: dict[str, str | None],
    history: list[dict[str, str]],
    user_message: str,
) -> str:
    client = get_client()
    context = build_idea_context(
        idea_context
    )

    try:
        history_limit = max(
            1,
            int(
                os.getenv(
                    "AI_CHAT_HISTORY_LIMIT",
                    "20"
                )
            )
        )
    except ValueError:
        history_limit = 20

    messages = [
        {
            "role": "system",
            "content": (
                CHAT_SYSTEM_PROMPT
                + "\n\n"
                + context
            ),
        }
    ]

    for message in history[-history_limit:]:
        if message["role"] in {
            "user",
            "assistant",
        }:
            messages.append(
                {
                    "role": message["role"],
                    "content": message["content"],
                }
            )

    messages.append(
        {
            "role": "user",
            "content": user_message,
        }
    )

    try:
        response = client.chat.completions.create(
            model=get_model(),
            messages=messages,
            reasoning_effort=get_reasoning_effort(),
            reasoning_format="hidden",
            temperature=0.7,
            max_completion_tokens=1200,
        )

        if not response.choices:
            raise AIServiceError(
                "Groq returned no choices"
            )

        content = response.choices[0].message.content

        if not content:
            raise AIServiceError(
                "Groq returned an empty response"
            )

        return content.strip()

    except groq.APIError as exc:
        raise AIServiceError(
            f"Groq request failed: {type(exc).__name__}"
        ) from exc


def plan_project_actions(
    project_context: str,
    history: list[dict[str, str]],
    user_message: str,
    *,
    now_local: str,
    timezone_name: str,
) -> ProjectActionPlan:
    history_limit = 12
    history_text = "\n".join(
        f"{item.get('role', '?').upper()}: {item.get('content', '')[:1800]}"
        for item in history[-history_limit:]
        if item.get("role") in {"user", "assistant"}
    )

    user_content = f"""
AKTUELLE ORTSZEIT: {now_local}
ZEITZONE: {timezone_name}

AKTUELLER PROJEKTKONTEXT:
{project_context[:18000]}

LETZTE CHAT-HISTORIE:
{history_text or '(leer)'}

NEUE BENUTZERNACHRICHT:
{user_message}
"""

    result = _json_completion(
        PROJECT_ACTION_SYSTEM_PROMPT,
        user_content,
        ProjectActionPlan,
        "project_action_plan",
        max_completion_tokens=1500,
        temperature=0.1,
    )
    return ProjectActionPlan.model_validate(result)


def continue_project(
    project_context: str,
    history: list[dict[str, str]],
    user_message: str,
) -> str:
    client = get_client()

    try:
        history_limit = max(
            1,
            int(
                os.getenv(
                    "AI_CHAT_HISTORY_LIMIT",
                    "20"
                )
            )
        )
    except ValueError:
        history_limit = 20

    messages = [
        {
            "role": "system",
            "content": (
                PROJECT_CHAT_SYSTEM_PROMPT
                + "\n\nAKTUELLER PROJEKTKONTEXT\n"
                + project_context
            ),
        }
    ]

    for message in history[-history_limit:]:
        if message["role"] in {
            "user",
            "assistant",
        }:
            messages.append(
                {
                    "role": message["role"],
                    "content": message["content"],
                }
            )

    messages.append(
        {
            "role": "user",
            "content": user_message,
        }
    )

    try:
        response = client.chat.completions.create(
            model=get_model(),
            messages=messages,
            reasoning_effort=get_reasoning_effort(),
            reasoning_format="hidden",
            temperature=0.6,
            max_completion_tokens=1400,
        )

        if not response.choices:
            raise AIServiceError(
                "Groq returned no choices"
            )

        content = response.choices[0].message.content

        if not content:
            raise AIServiceError(
                "Groq returned an empty response"
            )

        return content.strip()

    except groq.APIError as exc:
        raise AIServiceError(
            f"Groq request failed: {type(exc).__name__}"
        ) from exc


RESEARCH_SYSTEM_PROMPT = """
Du bist der Recherche-Assistent eines persoenlichen Ideen- und Projektarchivs.

Du erhaeltst den Kontext einer Idee oder eines Projekts sowie nummerierte
Web-Suchergebnisse. Fasse nur Aussagen zusammen, die durch diese Ergebnisse
plausibel gestuetzt werden. Erfinde keine Marktgroessen, Preise, Features oder
Fakten. Wenn die Quellenlage duenn oder widerspruechlich ist, sage das klar.

Struktur:
- Kurzfazit
- Was existiert bereits / relevante Ansaetze
- Chancen oder interessante Erkenntnisse
- Risiken / offene Fragen
- Was als Naechstes geprueft werden sollte

Verweise bei konkreten Web-Aussagen mit [1], [2] usw. auf die nummerierten
Quellen. Antworte auf Deutsch.
""" + BASE_FORMATTING


RECAP_SYSTEM_PROMPT = """
Du bist ein ruhiger persoenlicher Assistent. Erstelle aus dem gelieferten
Tagesstatus einen sehr kurzen, nuetzlichen Abendrueckblick auf Deutsch.

Regeln:
- Keine erfundenen Fakten.
- Maximal etwa 12 kurze Zeilen.
- Nenne nur Dinge, die in den gelieferten Daten stehen.
- Hebe hoechstens zwei Dinge hervor, die morgen Aufmerksamkeit verdienen.
- Wenn wenig passiert ist, sage das knapp statt kuenstlich Wichtigkeit zu erzeugen.
- Keine Motivationsfloskeln.
""" + BASE_FORMATTING


def plain_completion(
    system_prompt: str,
    user_content: str,
    *,
    max_completion_tokens: int = 1800,
    temperature: float = 0.4,
) -> str:
    client = get_client()

    try:
        response = client.chat.completions.create(
            model=get_model(),
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_content,
                },
            ],
            reasoning_effort=get_reasoning_effort(),
            reasoning_format="hidden",
            temperature=temperature,
            max_completion_tokens=max_completion_tokens,
        )

        if not response.choices:
            raise AIServiceError(
                "Groq returned no choices"
            )

        content = response.choices[0].message.content

        if not content:
            raise AIServiceError(
                "Groq returned an empty response"
            )

        return content.strip()

    except groq.APIError as exc:
        raise AIServiceError(
            f"Groq request failed: {type(exc).__name__}"
        ) from exc


def summarize_research(
    context: str,
    query: str,
    sources: list[dict[str, str]],
    *,
    deep: bool,
) -> str:
    source_text = "\n\n".join(
        "\n".join(
            [
                f"[{index}] {source['title']}",
                f"URL: {source['url']}",
                f"Snippet: {source.get('snippet') or '(kein Snippet)' }",
            ]
        )
        for index, source in enumerate(
            sources,
            start=1,
        )
    )

    mode_text = (
        "Vertiefte Recherche"
        if deep
        else "Kurze Recherche"
    )

    user_content = (
        f"MODUS: {mode_text}\n\n"
        f"KONTEXT:\n{context}\n\n"
        f"RECHERCHEFRAGE:\n{query}\n\n"
        f"WEB-ERGEBNISSE:\n{source_text}"
    )

    return plain_completion(
        RESEARCH_SYSTEM_PROMPT,
        user_content,
        max_completion_tokens=(
            2200 if deep else 1400
        ),
        temperature=0.25,
    )


def build_daily_recap(
    status_text: str,
) -> str:
    return plain_completion(
        RECAP_SYSTEM_PROMPT,
        status_text,
        max_completion_tokens=700,
        temperature=0.35,
    )


class BusinessOpportunityDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    tagline: str
    problem: str
    solution: str
    target_customer: str
    monetization: str
    differentiation: str
    technical_approach: str
    mvp: str
    validation_steps: list[str]
    strengths: list[str]
    risks: list[str]
    recommendation: Literal["pursue", "watch", "skip"]
    recommendation_reason: str
    difficulty_score: int = Field(ge=1, le=10)
    effort_score: int = Field(ge=1, le=10)
    start_capital_score: int = Field(ge=1, le=10)
    scalability_score: int = Field(ge=1, le=10)
    market_potential_score: int = Field(ge=1, le=10)
    monetization_score: int = Field(ge=1, le=10)
    competition_score: int = Field(ge=1, le=10)
    automation_score: int = Field(ge=1, le=10)
    time_to_revenue_score: int = Field(ge=1, le=10)
    personal_fit_score: int = Field(ge=1, le=10)
    evidence_summary: str


class BusinessOpportunityDraftSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    opportunities: list[BusinessOpportunityDraft]


BUSINESS_GENERATOR_SYSTEM_PROMPT = """
Du bist ein kritischer Business-Ideen-Analyst fuer einen persoenlichen
Assistenten. Du sollst konkrete, realistisch pruefbare Businessideen erzeugen,
die zum gelieferten Benutzerprofil passen.

Wichtige Regeln:
- Antworte auf Deutsch.
- Vermeide generische Ideen wie "noch ein KI-Chatbot", ausser es gibt eine
  konkrete Nische, ein scharfes Problem und echte Differenzierung.
- Bevorzuge Ideen, die mit dem angegebenen Budget, Zeitbudget und technischen
  Niveau als kleiner MVP testbar sind.
- Bewerte kritisch. Nicht jede Idee muss gut sein.
- Erfinde KEINE aktuellen Marktgroessen, Nutzerzahlen, Umsaetze oder
  Wettbewerbsfakten. Ohne Webquellen sind Marktannahmen Hypothesen.
- Schwierigkeit, Aufwand, Kapitalbedarf und Wettbewerbsdruck: 10 bedeutet
  schwierig/hoch/unguenstig.
- Skalierbarkeit, Marktpotenzial, Monetarisierbarkeit, Automatisierbarkeit,
  Time-to-Revenue und persoenlicher Fit: 10 bedeutet gut/stark/guenstig.
- Time-to-Revenue 10 bedeutet voraussichtlich schnell validier- bzw.
  monetarisierbar, nicht garantiertes Einkommen.
- Ein MVP muss bewusst klein sein.
- validation_steps sollen billige Tests VOR grossem Bauaufwand sein.
- evidence_summary muss klar sagen, dass es sich ohne Webrecherche um eine
  Hypothese handelt.
"""


BUSINESS_RADAR_SYSTEM_PROMPT = """
Du bist ein Opportunity-Radar. Du erhaeltst aktuelle Web-Suchergebnisse und ein
Benutzerprofil. Leite daraus konkrete, pruefbare Businesschancen ab.

Regeln:
- Antworte auf Deutsch.
- Nutze nur Signale, die in den gelieferten Web-Ergebnissen plausibel sichtbar
  sind. Erfinde keine Marktgroessen, Preise, Trends oder Wettbewerber.
- evidence_summary muss die wichtigsten Web-Signale mit [1], [2] usw.
  referenzieren.
- Eine News allein ist noch keine Businesschance. Erklaere das Problem, die
  Zielgruppe und warum jetzt ein Test sinnvoll sein koennte.
- Bevorzuge Chancen, die zum Budget, Zeitbudget und technischen Niveau passen.
- Schwierigkeit, Aufwand, Kapitalbedarf und Wettbewerbsdruck: 10 = hoch.
- Skalierbarkeit, Marktpotenzial, Monetarisierbarkeit, Automatisierbarkeit,
  Time-to-Revenue und persoenlicher Fit: 10 = gut/stark.
- Sei skeptisch: recommendation darf pursue, watch oder skip sein.
- Der MVP und die Validierung muessen klein und realistisch bleiben.
"""


BUSINESS_ANALYSIS_PROMPTS: dict[str, str] = {
    "scalability": """
Analysiere ausschliesslich die Skalierbarkeit dieser Businesschance.

Bewerte getrennt:
- technische Skalierbarkeit
- operative Skalierbarkeit / manueller Aufwand
- Vertrieb und Kundengewinnung
- Internationalisierung
- Margen- und Kostenstruktur
- wichtigste Skalierungsgrenze

Nenne konkrete Hebel und klare Warnsignale. Keine erfundenen Marktwerte.
""",
    "implementation": """
Entwirf eine realistische technische und operative Umsetzung dieser
Businesschance.

- kleinster testbarer MVP
- Architektur / Komponenten
- externe APIs oder Abhaengigkeiten
- Betrieb und laufende Kostenarten
- schwierigste technische Stellen
- 3 Phasen bis zu einem zahlungsbereiten Testkunden

Kein riesiger Jahresplan. Bevorzuge schnelle Validierung.
""",
    "validation": """
Erstelle einen Validation-Plan, bevor viel gebaut wird.

- wichtigste riskante Annahmen
- 3 bis 5 billige Experimente
- fuer jedes Experiment: Hypothese, Ablauf, Erfolgskriterium, Stop-Kriterium
- was maximal gebaut werden darf, bevor echte Nachfrage sichtbar ist
- welche Signale fuer "weiter", "anpassen" oder "stoppen" sprechen
""",
    "competition": """
Fuehre einen aktuellen Konkurrenz- und Alternativen-Check anhand der
mitgelieferten Webquellen durch.

- direkte oder indirekte Alternativen
- wie Nutzer das Problem heute loesen
- erkennbare Differenzierungsmoeglichkeiten
- moegliche Markteintrittsbarrieren
- was vor einem Bau unbedingt noch verifiziert werden muss

Belege konkrete Webaussagen mit [1], [2] usw. Wenn die Quellenlage schwach
ist, sage das klar. Keine erfundenen Preise oder Features.
""",
}


def _business_profile_text(profile: dict[str, object]) -> str:
    return "\n".join(
        [
            "BUSINESS-PROFIL",
            f"Bevorzugte Arten: {', '.join(profile.get('preferred_types') or []) or '(offen)'}",
            f"Ziele: {', '.join(profile.get('goals') or []) or '(offen)'}",
            f"Max. Startbudget: {profile.get('budget_max') if profile.get('budget_max') is not None else '(offen)'} EUR",
            f"Zeit pro Woche: {profile.get('hours_per_week') if profile.get('hours_per_week') is not None else '(offen)'} Stunden",
            f"Technisches Niveau: {profile.get('technical_level') or 'high'}",
            f"Marktfokus: {profile.get('market_scope') or 'global'}",
            f"Interessen / Staerken: {profile.get('interests') or '(offen)'}",
            f"Vermeiden: {profile.get('avoid_topics') or '(nichts angegeben)'}",
        ]
    )


def generate_business_opportunities(
    profile: dict[str, object],
    *,
    focus: str | None,
    count: int,
) -> BusinessOpportunityDraftSet:
    content = (
        _business_profile_text(profile)
        + "\n\nGEWUENSCHTER FOKUS\n"
        + (focus.strip() if focus and focus.strip() else "Breit suchen, aber Profil streng beachten.")
        + f"\n\nErzeuge {count} deutlich unterschiedliche Chancen."
    )

    result = _json_completion(
        BUSINESS_GENERATOR_SYSTEM_PROMPT,
        content,
        BusinessOpportunityDraftSet,
        "business_opportunity_generation",
        max_completion_tokens=4200,
        temperature=0.75,
    )
    parsed = BusinessOpportunityDraftSet.model_validate(result)
    parsed.opportunities = parsed.opportunities[:count]
    return parsed


def generate_business_radar(
    profile: dict[str, object],
    *,
    focus: str,
    sources: list[dict[str, str]],
    count: int,
) -> BusinessOpportunityDraftSet:
    source_text = "\n\n".join(
        "\n".join(
            [
                f"[{index}] {source['title']}",
                f"URL: {source['url']}",
                f"Snippet: {source.get('snippet') or '(kein Snippet)'}",
            ]
        )
        for index, source in enumerate(sources, start=1)
    )

    content = (
        _business_profile_text(profile)
        + f"\n\nRADAR-FOKUS\n{focus.strip()}"
        + f"\n\nAKTUELLE WEB-SIGNALE\n{source_text}"
        + f"\n\nLeite maximal {count} unterschiedliche, konkrete Chancen ab."
    )

    result = _json_completion(
        BUSINESS_RADAR_SYSTEM_PROMPT,
        content,
        BusinessOpportunityDraftSet,
        "business_opportunity_radar",
        max_completion_tokens=4800,
        temperature=0.45,
    )
    parsed = BusinessOpportunityDraftSet.model_validate(result)
    parsed.opportunities = parsed.opportunities[:count]
    return parsed


def analyze_business_opportunity(
    context: str,
    mode: str,
    *,
    sources: list[dict[str, str]] | None = None,
) -> str:
    prompt = BUSINESS_ANALYSIS_PROMPTS.get(mode)
    if prompt is None:
        raise AIServiceError("Unknown business analysis mode")

    source_text = ""
    if sources:
        source_text = "\n\nWEB-QUELLEN\n" + "\n\n".join(
            "\n".join(
                [
                    f"[{index}] {source['title']}",
                    f"URL: {source['url']}",
                    f"Snippet: {source.get('snippet') or '(kein Snippet)'}",
                ]
            )
            for index, source in enumerate(sources, start=1)
        )

    return plain_completion(
        prompt + BASE_FORMATTING,
        context + source_text,
        max_completion_tokens=2200 if mode == "competition" else 1800,
        temperature=0.3,
    )


class NewsDigestItemDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Literal["germany", "world", "tech", "ai", "business"]
    source_index: int = Field(ge=1)
    headline: str
    summary: str
    why_relevant: str
    importance_score: int = Field(ge=1, le=10)
    personal_relevance_score: int = Field(ge=1, le=10)
    tags: list[str]


class NewsDigestDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overview: str
    items: list[NewsDigestItemDraft]


NEWS_DIGEST_SYSTEM_PROMPT = """
Du bist der Nachrichten-Kurator eines persoenlichen Assistenten.
Du erhaeltst aktuelle Web-Suchergebnisse, gruppiert nach Themen, sowie einen
knappen persoenlichen Kontext.

Regeln:
- Antworte auf Deutsch.
- Nutze ausschliesslich Aussagen, die durch die gelieferten Quellen plausibel
  gestuetzt werden.
- source_index MUSS auf genau eine gelieferte Quelle zeigen.
- category muss zur Kategorie dieser Quelle passen.
- Erfinde keine Daten, Zitate, Preise, Ereignisse oder Aktualitaetsangaben.
- Bevorzuge wichtige Entwicklungen statt Clickbait und Dubletten.
- summary: 2 bis 4 kurze Saetze.
- why_relevant: knapp erklaeren, warum die Meldung allgemein oder fuer den
  persoenlichen Kontext interessant ist. Keinen persoenlichen Bezug erfinden.
- importance_score: allgemeine Wichtigkeit 1 bis 10.
- personal_relevance_score: Bezug zu Interessen, Projekten und Businesschancen
  1 bis 10.
- tags: hoechstens 5 kurze Begriffe.
- Pro Kategorie hoechstens 4 Meldungen, insgesamt hoechstens 16.
- overview: kurzer Gesamtueberblick in 2 bis 4 Saetzen.
"""


DAILY_BRIEF_SYSTEM_PROMPT = """
Du bist der Daily-Brief-Assistent eines persoenlichen Produktivitaetssystems.
Bereite ausschliesslich den gelieferten persoenlichen Tagesstatus auf Deutsch auf.

Regeln:
- Erfinde keine Fakten, Aufgaben, Termine, Projekte oder Erinnerungen.
- Erwaehne KEINE aktuellen Nachrichten, Medienmeldungen oder externen Ereignisse.
  Ein separater, technisch validierter News-Abschnitt wird spaeter angehaengt.
- Priorisiere heute faellige Dinge, Ueberfaelliges, Reminder und aktive Projekte.
- Danach duerfen Ideen-Inbox und Businesschancen knapp erwaehnt werden.
- Keine Motivationsfloskeln.
- Fehlende Bereiche einfach weglassen.
""" + BASE_FORMATTING


def generate_news_digest(
    sources: list[dict[str, str]],
    *,
    personal_context: str,
) -> NewsDigestDraft:
    source_text = "\n\n".join(
        "\n".join([
            f"[{index}] Kategorie: {source['category']}",
            f"Titel: {source['title']}",
            f"URL: {source['url']}",
            f"Datumshinweis: {source.get('published_at') or '(nicht verfuegbar)'}",
            f"Snippet: {source.get('snippet') or '(kein Snippet)'}",
        ])
        for index, source in enumerate(sources, start=1)
    )

    result = _json_completion(
        NEWS_DIGEST_SYSTEM_PROMPT,
        "PERSOENLICHER KONTEXT\n" + personal_context
        + "\n\nAKTUELLE WEB-QUELLEN\n" + source_text,
        NewsDigestDraft,
        "personal_news_digest",
        max_completion_tokens=4200,
        temperature=0.25,
    )
    return NewsDigestDraft.model_validate(result)




class NewsCategoryItemDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_index: int = Field(ge=1)
    headline: str
    summary: str
    bullet_points: list[str]
    detail_summary: str
    why_relevant: str
    importance_score: int = Field(ge=1, le=10)
    personal_relevance_score: int = Field(ge=1, le=10)
    tags: list[str]


class NewsCategoryDigestDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[NewsCategoryItemDraft]


NEWS_CATEGORY_DIGEST_SYSTEM_PROMPT = """
Du bist der Nachrichten-Kurator eines persoenlichen Assistenten.
Du bearbeitest GENAU EINE Nachrichtenkategorie und erhaeltst aktuelle
Web-Suchergebnisse sowie – sofern abrufbar – extrahierten Artikeltext.

Regeln:
- Antworte auf Deutsch.
- Nutze ausschliesslich Aussagen, die durch die jeweilige gelieferte Quelle
  gestuetzt werden.
- source_index MUSS auf genau eine gelieferte Quelle zeigen.
- Erfinde keine Daten, Zitate, Preise, Ereignisse oder Aktualitaetsangaben.
- Waehle NUR konkrete einzelne Nachrichten/Artikel. Verwirf Startseiten,
  Ressortseiten, Themenuebersichten, allgemeine News-Sammlungen und Seiten, die
  lediglich sagen, wo man Nachrichten finden kann.
- Bevorzuge wichtige konkrete Entwicklungen statt Clickbait und Dubletten.
- headline: praezise sachliche Ueberschrift zum konkreten Ereignis. Sie darf eine
  generische Quell-Ueberschrift ersetzen, muss aber vollstaendig von der Quelle
  gedeckt sein.
- summary: 1 bis 2 kurze Saetze als sehr kompakte Einordnung.
- bullet_points: 3 bis 5 kurze, konkrete Stichpunkte mit den wichtigsten Fakten.
- detail_summary: ausfuehrliche, eigenstaendig formulierte Zusammenfassung des
  Beitrags in etwa 5 bis 9 Saetzen. Nicht lange woertlich aus der Quelle kopieren.
- why_relevant: 1 bis 2 kurze Saetze, warum die Meldung allgemein oder fuer den
  persoenlichen Kontext interessant sein kann. Keinen persoenlichen Bezug erfinden.
- importance_score: allgemeine Wichtigkeit 1 bis 10.
- personal_relevance_score: Bezug zu Interessen, Projekten und Businesschancen
  1 bis 10.
- tags: hoechstens 5 kurze Begriffe.
- Waehle unterschiedliche Meldungen; mehrere Quellen zum gleichen Ereignis sollen
  nicht als mehrere Meldungen ausgegeben werden.
"""


def generate_news_category_digest(
    category: str,
    sources: list[dict[str, str]],
    *,
    personal_context: str,
    max_items: int = 5,
) -> NewsCategoryDigestDraft:
    if not sources:
        return NewsCategoryDigestDraft(items=[])

    safe_max = max(1, min(max_items, 8))
    source_text = "\n\n".join(
        "\n".join([
            f"[{index}] Titel: {source['title']}",
            f"URL: {source['url']}",
            f"Datumshinweis: {source.get('published_at') or '(nicht verfuegbar)'}",
            f"Snippet: {source.get('snippet') or '(kein Snippet)'}",
            f"Artikeltext: {source.get('content') or '(nicht abrufbar)'}",
        ])
        for index, source in enumerate(sources, start=1)
    )

    result = _json_completion(
        NEWS_CATEGORY_DIGEST_SYSTEM_PROMPT,
        f"KATEGORIE: {category}\n"
        f"ZIEL: Waehle bis zu {safe_max} verschiedene wichtige Meldungen. "
        f"Wenn mindestens {safe_max} brauchbare Quellen vorhanden sind, waehle "
        f"moeglichst {safe_max}.\n\n"
        "PERSOENLICHER KONTEXT\n" + personal_context
        + "\n\nAKTUELLE WEB-QUELLEN\n" + source_text,
        NewsCategoryDigestDraft,
        f"news_{category}_digest",
        max_completion_tokens=4800,
        temperature=0.2,
    )
    digest = NewsCategoryDigestDraft.model_validate(result)
    digest.items = digest.items[:safe_max]
    return digest


def build_daily_brief(status_text: str, *, length: str) -> str:
    length_hint = {
        "compact": "Sehr kompakt: maximal etwa 18 kurze Zeilen.",
        "detailed": "Ausfuehrlich, aber fokussiert: maximal etwa 55 kurze Zeilen.",
    }.get(length, "Normaler Umfang: maximal etwa 35 kurze Zeilen.")

    return plain_completion(
        DAILY_BRIEF_SYSTEM_PROMPT + "\n" + length_hint,
        status_text,
        max_completion_tokens=1800 if length == "detailed" else 1200,
        temperature=0.25,
    )


class PlannedDayItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: str
    end: str
    title: str
    kind: Literal["task", "focus", "break", "note"]
    reason: str
    task_id: int | None = None
    project_id: int | None = None


class PlannedDay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    items: list[PlannedDayItem]


DAY_PLAN_SYSTEM_PROMPT = """
Du bist die Tagesplanungs-KI eines persoenlichen Assistenten.

Du erhaeltst:
- ein Datum und einen erlaubten Tageszeitraum,
- bereits feste Kalendertermine,
- offene Aufgaben mit IDs, Prioritaeten und Faelligkeiten,
- Erinnerungen,
- optional einen zusaetzlichen Wunsch des Benutzers.

Erstelle einen realistischen Plan fuer die noch freie Zeit.

Regeln:
- Plane NIEMALS ueber feste Kalendertermine hinweg.
- Plane nur innerhalb des angegebenen Tageszeitraums.
- Beruecksichtige zuerst ueberfaellige, heute faellige, laufende und hoch priorisierte Aufgaben.
- Verwende nur Task-IDs und Projekt-IDs, die im Kontext vorkommen.
- Wenn keine konkrete Aufgabe passt, darf ein Fokusblock ohne Task-ID entstehen.
- Plane bewusst Luft zwischen laengeren Bloecken ein.
- Ein Block soll normalerweise 30 bis 120 Minuten dauern.
- Pausen duerfen 10 bis 30 Minuten dauern.
- Ueberplane den Tag nicht. Wenige realistische Bloecke sind besser als ein voller Wunschzettel.
- Schreibe Titel und Begruendungen auf Deutsch.
- Uhrzeiten muessen exakt im Format HH:MM ausgegeben werden.
- start muss vor end liegen.
- Fuer reine Hinweise ohne Zeitbedarf verwende kind=note, aber nur sparsam.
- summary fasst den Plan in 2 bis 4 kurzen Saetzen zusammen.
"""


def generate_day_plan(context: str) -> PlannedDay:
    result = _json_completion(
        DAY_PLAN_SYSTEM_PROMPT,
        context,
        PlannedDay,
        "daily_schedule",
        max_completion_tokens=1800,
        temperature=0.35,
    )
    return PlannedDay.model_validate(result)
