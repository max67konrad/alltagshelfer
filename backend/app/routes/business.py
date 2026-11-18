from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_auth
from app.database import get_db
from app.models import (
    BusinessAIOutput,
    BusinessAIOutputSource,
    BusinessOpportunity,
    BusinessProfile,
    BusinessRadarRun,
    BusinessRadarSource,
    Idea,
)
from app.schemas import (
    BusinessAIOutputRead,
    BusinessAIMode,
    BusinessGenerateRequest,
    BusinessOpportunityRead,
    BusinessOpportunityStatus,
    BusinessOpportunityUpdate,
    BusinessProfileRead,
    BusinessProfileUpdate,
    BusinessRadarRequest,
    BusinessRadarResponse,
    BusinessRadarRunRead,
    BusinessSourceRead,
    IdeaRead,
)
from app.services.ai import (
    AIServiceError,
    BusinessOpportunityDraft,
    analyze_business_opportunity,
    generate_business_opportunities,
    generate_business_radar,
)
from app.services.research import (
    ResearchServiceError,
    collect_research_results,
)


router = APIRouter(
    prefix="/business",
    tags=["business"],
    dependencies=[Depends(require_auth)],
)

DbSession = Annotated[Session, Depends(get_db)]


DEFAULT_PROFILE = {
    "preferred_types": [
        "saas",
        "apps",
        "automation",
        "ai",
    ],
    "goals": [
        "side_income",
        "scalable",
        "long_term",
    ],
    "budget_max": 500,
    "hours_per_week": 10,
    "technical_level": "high",
    "market_scope": "global",
    "interests": (
        "Software, Automatisierung, KI, Apps, "
        "Homelab, Entwickler-Tools"
    ),
    "avoid_topics": None,
}


def _get_profile(db: Session) -> BusinessProfile:
    profile = db.get(BusinessProfile, 1)
    if profile is not None:
        return profile

    profile = BusinessProfile(
        id=1,
        **DEFAULT_PROFILE,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def _profile_payload(profile: BusinessProfile) -> dict[str, object]:
    return {
        "preferred_types": profile.preferred_types,
        "goals": profile.goals,
        "budget_max": profile.budget_max,
        "hours_per_week": profile.hours_per_week,
        "technical_level": profile.technical_level,
        "market_scope": profile.market_scope,
        "interests": profile.interests,
        "avoid_topics": profile.avoid_topics,
    }


def _score(draft: BusinessOpportunityDraft) -> float:
    positive = [
        (draft.scalability_score, 1.2),
        (draft.market_potential_score, 1.3),
        (draft.monetization_score, 1.2),
        (draft.automation_score, 0.8),
        (draft.time_to_revenue_score, 1.0),
        (draft.personal_fit_score, 1.4),
    ]
    inverted = [
        (draft.difficulty_score, 0.8),
        (draft.effort_score, 0.8),
        (draft.start_capital_score, 0.6),
        (draft.competition_score, 0.9),
    ]

    weighted = sum(value * weight for value, weight in positive)
    weighted += sum((11 - value) * weight for value, weight in inverted)
    weights = sum(weight for _, weight in positive + inverted)
    return round(weighted / weights, 1)


def _list_text(values: list[str]) -> str:
    return "\n".join(
        f"- {value.strip()}"
        for value in values
        if value.strip()
    )


def _create_opportunity(
    db: Session,
    draft: BusinessOpportunityDraft,
    *,
    source: str,
    evidence_level: str,
    radar_run_id: int | None = None,
) -> BusinessOpportunity:
    opportunity = BusinessOpportunity(
        title=draft.title.strip()[:200],
        tagline=draft.tagline.strip()[:500],
        problem=draft.problem.strip(),
        solution=draft.solution.strip(),
        target_customer=draft.target_customer.strip(),
        monetization=draft.monetization.strip(),
        differentiation=draft.differentiation.strip(),
        technical_approach=draft.technical_approach.strip(),
        mvp=draft.mvp.strip(),
        validation_steps=_list_text(draft.validation_steps),
        strengths=_list_text(draft.strengths),
        risks=_list_text(draft.risks),
        recommendation=draft.recommendation,
        recommendation_reason=draft.recommendation_reason.strip(),
        difficulty_score=draft.difficulty_score,
        effort_score=draft.effort_score,
        start_capital_score=draft.start_capital_score,
        scalability_score=draft.scalability_score,
        market_potential_score=draft.market_potential_score,
        monetization_score=draft.monetization_score,
        competition_score=draft.competition_score,
        automation_score=draft.automation_score,
        time_to_revenue_score=draft.time_to_revenue_score,
        personal_fit_score=draft.personal_fit_score,
        total_score=_score(draft),
        source=source,
        evidence_level=evidence_level,
        evidence_summary=draft.evidence_summary.strip(),
        status="new",
        radar_run_id=radar_run_id,
    )
    db.add(opportunity)
    return opportunity


def _source_read(source: object) -> BusinessSourceRead:
    return BusinessSourceRead.model_validate(source)


def _opportunity_read(
    opportunity: BusinessOpportunity,
) -> BusinessOpportunityRead:
    radar_sources: list[BusinessSourceRead] = []
    if opportunity.radar_run is not None:
        radar_sources = [
            _source_read(source)
            for source in opportunity.radar_run.sources
        ]

    return BusinessOpportunityRead(
        id=opportunity.id,
        title=opportunity.title,
        tagline=opportunity.tagline,
        problem=opportunity.problem,
        solution=opportunity.solution,
        target_customer=opportunity.target_customer,
        monetization=opportunity.monetization,
        differentiation=opportunity.differentiation,
        technical_approach=opportunity.technical_approach,
        mvp=opportunity.mvp,
        validation_steps=opportunity.validation_steps,
        strengths=opportunity.strengths,
        risks=opportunity.risks,
        recommendation=opportunity.recommendation,
        recommendation_reason=opportunity.recommendation_reason,
        difficulty_score=opportunity.difficulty_score,
        effort_score=opportunity.effort_score,
        start_capital_score=opportunity.start_capital_score,
        scalability_score=opportunity.scalability_score,
        market_potential_score=opportunity.market_potential_score,
        monetization_score=opportunity.monetization_score,
        competition_score=opportunity.competition_score,
        automation_score=opportunity.automation_score,
        time_to_revenue_score=opportunity.time_to_revenue_score,
        personal_fit_score=opportunity.personal_fit_score,
        total_score=opportunity.total_score,
        source=opportunity.source,
        evidence_level=opportunity.evidence_level,
        evidence_summary=opportunity.evidence_summary,
        status=opportunity.status,
        radar_run_id=opportunity.radar_run_id,
        linked_idea_id=opportunity.linked_idea_id,
        created_at=opportunity.created_at,
        updated_at=opportunity.updated_at,
        radar_sources=radar_sources,
    )


def _output_read(output: BusinessAIOutput) -> BusinessAIOutputRead:
    return BusinessAIOutputRead(
        id=output.id,
        opportunity_id=output.opportunity_id,
        mode=output.mode,
        content=output.content,
        created_at=output.created_at,
        sources=[
            _source_read(source)
            for source in output.sources
        ],
    )


def _opportunity_context(opportunity: BusinessOpportunity) -> str:
    return "\n".join(
        [
            f"BUSINESSCHANCE #{opportunity.id}",
            f"Titel: {opportunity.title}",
            f"Kurzidee: {opportunity.tagline}",
            f"Problem: {opportunity.problem}",
            f"Loesung: {opportunity.solution}",
            f"Zielkunde: {opportunity.target_customer}",
            f"Monetarisierung: {opportunity.monetization}",
            f"Differenzierung: {opportunity.differentiation}",
            f"Technik: {opportunity.technical_approach}",
            f"MVP: {opportunity.mvp}",
            f"Validierung: {opportunity.validation_steps}",
            f"Staerken: {opportunity.strengths}",
            f"Risiken: {opportunity.risks}",
            f"Empfehlung: {opportunity.recommendation} - {opportunity.recommendation_reason}",
            f"Gesamtscore: {opportunity.total_score}/10",
        ]
    )


def _get_opportunity(db: Session, opportunity_id: int) -> BusinessOpportunity:
    opportunity = db.get(BusinessOpportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="Business opportunity not found")
    return opportunity


@router.get("/profile", response_model=BusinessProfileRead)
def get_business_profile(db: DbSession):
    return _get_profile(db)


@router.put("/profile", response_model=BusinessProfileRead)
def update_business_profile(
    payload: BusinessProfileUpdate,
    db: DbSession,
):
    profile = _get_profile(db)
    data = payload.model_dump(exclude_unset=True)

    if "preferred_types" in data and data["preferred_types"] is not None:
        data["preferred_types"] = list(dict.fromkeys(
            value.strip().lower()[:40]
            for value in data["preferred_types"]
            if value.strip()
        ))[:12]
    if "goals" in data and data["goals"] is not None:
        data["goals"] = list(dict.fromkeys(
            value.strip().lower()[:40]
            for value in data["goals"]
            if value.strip()
        ))[:12]

    for field, value in data.items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile


@router.get("/opportunities", response_model=list[BusinessOpportunityRead])
def list_business_opportunities(
    db: DbSession,
    status: BusinessOpportunityStatus | None = None,
):
    query = select(BusinessOpportunity)
    if status is not None:
        query = query.where(BusinessOpportunity.status == status)

    opportunities = db.scalars(
        query.order_by(
            BusinessOpportunity.total_score.desc(),
            BusinessOpportunity.created_at.desc(),
        )
    ).all()
    return [_opportunity_read(item) for item in opportunities]


@router.get("/opportunities/{opportunity_id}", response_model=BusinessOpportunityRead)
def get_business_opportunity(
    opportunity_id: int,
    db: DbSession,
):
    return _opportunity_read(_get_opportunity(db, opportunity_id))


@router.patch("/opportunities/{opportunity_id}", response_model=BusinessOpportunityRead)
def update_business_opportunity(
    opportunity_id: int,
    payload: BusinessOpportunityUpdate,
    db: DbSession,
):
    opportunity = _get_opportunity(db, opportunity_id)
    opportunity.status = payload.status
    db.commit()
    db.refresh(opportunity)
    return _opportunity_read(opportunity)


@router.post("/generate", response_model=list[BusinessOpportunityRead])
def generate_opportunities(
    payload: BusinessGenerateRequest,
    db: DbSession,
):
    profile = _get_profile(db)
    try:
        result = generate_business_opportunities(
            _profile_payload(profile),
            focus=payload.focus,
            count=payload.count,
        )
    except AIServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    opportunities = [
        _create_opportunity(
            db,
            draft,
            source="generated",
            evidence_level="hypothesis",
        )
        for draft in result.opportunities
    ]
    db.commit()
    for opportunity in opportunities:
        db.refresh(opportunity)
    return [_opportunity_read(item) for item in opportunities]


@router.get("/radar", response_model=list[BusinessRadarRunRead])
def list_radar_runs(db: DbSession):
    return db.scalars(
        select(BusinessRadarRun)
        .order_by(BusinessRadarRun.created_at.desc(), BusinessRadarRun.id.desc())
        .limit(20)
    ).all()


@router.post("/radar", response_model=BusinessRadarResponse)
def run_opportunity_radar(
    payload: BusinessRadarRequest,
    db: DbSession,
):
    profile = _get_profile(db)
    year = datetime.now().year
    type_hint = " ".join(profile.preferred_types[:6])
    market_hint = {
        "germany": "Deutschland",
        "europe": "Europa",
        "global": "international global",
    }.get(profile.market_scope, "")
    query = (
        f"{payload.focus.strip()} {type_hint} {market_hint} "
        f"Software SaaS KI Automatisierung Probleme Trends {year}"
    ).strip()

    try:
        results = collect_research_results(
            query,
            deep=True,
            time_range="month",
        )
        if len(results) < 4:
            fallback = collect_research_results(query, deep=True)
            seen = {item.url for item in results}
            results.extend(
                item for item in fallback
                if item.url not in seen
            )
            results = results[:16]
    except ResearchServiceError as exc:
        raise HTTPException(status_code=502, detail="Web search unavailable") from exc

    if not results:
        raise HTTPException(status_code=502, detail="No current web signals found")

    sources = [
        {
            "title": item.title,
            "url": item.url,
            "snippet": item.snippet,
        }
        for item in results
    ]

    try:
        generated = generate_business_radar(
            _profile_payload(profile),
            focus=payload.focus,
            sources=sources,
            count=payload.count,
        )
    except AIServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    run = BusinessRadarRun(
        focus=payload.focus.strip(),
        query=query,
        summary=generated.summary.strip(),
    )
    db.add(run)
    db.flush()

    for source in sources:
        db.add(BusinessRadarSource(
            radar_run_id=run.id,
            title=source["title"][:500],
            url=source["url"],
            snippet=source["snippet"],
        ))

    opportunities = [
        _create_opportunity(
            db,
            draft,
            source="radar",
            evidence_level="web_signals",
            radar_run_id=run.id,
        )
        for draft in generated.opportunities
    ]

    db.commit()
    db.refresh(run)
    for opportunity in opportunities:
        db.refresh(opportunity)

    return BusinessRadarResponse(
        run=BusinessRadarRunRead.model_validate(run),
        opportunities=[_opportunity_read(item) for item in opportunities],
    )


@router.get(
    "/opportunities/{opportunity_id}/ai",
    response_model=list[BusinessAIOutputRead],
)
def list_business_ai_outputs(
    opportunity_id: int,
    db: DbSession,
):
    _get_opportunity(db, opportunity_id)
    outputs = db.scalars(
        select(BusinessAIOutput)
        .where(BusinessAIOutput.opportunity_id == opportunity_id)
        .order_by(BusinessAIOutput.created_at.desc(), BusinessAIOutput.id.desc())
    ).all()
    return [_output_read(item) for item in outputs]


@router.post(
    "/opportunities/{opportunity_id}/ai/{mode}",
    response_model=BusinessAIOutputRead,
)
def run_business_ai_analysis(
    opportunity_id: int,
    mode: BusinessAIMode,
    db: DbSession,
):
    opportunity = _get_opportunity(db, opportunity_id)
    sources: list[dict[str, str]] = []

    if mode == "competition":
        search_query = (
            f"{opportunity.title} {opportunity.target_customer[:300]} "
            "Konkurrenz Alternativen Software Preise Erfahrungen"
        )
        try:
            results = collect_research_results(search_query, deep=True)
        except ResearchServiceError as exc:
            raise HTTPException(status_code=502, detail="Web search unavailable") from exc
        sources = [
            {
                "title": item.title,
                "url": item.url,
                "snippet": item.snippet,
            }
            for item in results
        ]

    try:
        content = analyze_business_opportunity(
            _opportunity_context(opportunity),
            mode,
            sources=sources or None,
        )
    except AIServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    output = BusinessAIOutput(
        opportunity_id=opportunity.id,
        mode=mode,
        content=content,
    )
    db.add(output)
    db.flush()

    for source in sources:
        db.add(BusinessAIOutputSource(
            output_id=output.id,
            title=source["title"][:500],
            url=source["url"],
            snippet=source["snippet"],
        ))

    db.commit()
    db.refresh(output)
    return _output_read(output)


@router.post(
    "/opportunities/{opportunity_id}/to-idea",
    response_model=IdeaRead,
)
def convert_business_opportunity_to_idea(
    opportunity_id: int,
    db: DbSession,
):
    opportunity = _get_opportunity(db, opportunity_id)

    if opportunity.linked_idea_id is not None:
        existing = db.get(Idea, opportunity.linked_idea_id)
        if existing is not None:
            return existing

    original = "\n\n".join([
        opportunity.tagline,
        f"Problem: {opportunity.problem}",
        f"Zielgruppe: {opportunity.target_customer}",
        f"Monetarisierung: {opportunity.monetization}",
        f"Business-Score: {opportunity.total_score}/10",
        f"Empfehlung: {opportunity.recommendation_reason}",
    ])

    idea = Idea(
        title=opportunity.title[:200],
        original_text=original,
        summary=opportunity.tagline,
        problem=opportunity.problem,
        solution=opportunity.solution,
        mvp=opportunity.mvp,
        difficulties=opportunity.risks,
        next_steps=opportunity.validation_steps,
        status="developing",
        source="business",
    )
    db.add(idea)
    db.flush()

    opportunity.linked_idea_id = idea.id
    opportunity.status = "converted"
    db.commit()
    db.refresh(idea)
    return idea
