"""
routes.py — CareerLens API routes.

All routes are mounted at root (no /api prefix).
Frontend calls: /jobs, /ingest, /analytics, /match, /resume/upload, etc.
"""

from __future__ import annotations

import logging
from datetime import date

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.jobs import (
    AnalyticsResponse,
    CareerSummary,
    CareerSummaryRequest,
    IngestionRequest,
    JobDiscoveryRequest,
    JobDiscoveryResponse,
    JobSearchResponse,
    LearningRecommendation,
    MatchResponse,
    ProfileAnalyticsRequest,
    ResumeMatchRequest,
    ResumeParseRequest,
    ResumeProfile,
)
from app.services.ai.career_summary import generate_career_summary
from app.services.ai.matcher import enrich_match_with_openrouter, score_resume_match
from app.services.analytics.market import build_market_analytics, build_profile_recommendations
from app.services.ingestion.pipeline import collect_jobs, list_sources
from app.services.resume.parser import parse_resume_pdf, parse_resume_text
from app.services.warehouse import upsert_job_posting

logger = logging.getLogger(__name__)
router = APIRouter()


# ─── Source info ──────────────────────────────────────────────────────────────

@router.get("/sources")
def get_sources() -> dict:
    """List all available job data sources and their connector info."""
    return {
        "sources": list_sources(),
        "default": "company",
    }


# ─── Job ingestion ────────────────────────────────────────────────────────────

@router.post("/ingest", response_model=JobSearchResponse)
def ingest_jobs(
    payload: IngestionRequest,
    db: Session = Depends(get_db),
) -> JobSearchResponse:
    """
    Scrape jobs from the specified source and persist to the warehouse.

    Supports filters: remote_only, experience_level, employment_type,
    salary_min, salary_max.
    """
    filters = {}
    if payload.remote_only:
        filters["remote_only"] = True
    if payload.experience_level:
        filters["experience_level"] = payload.experience_level
    if payload.employment_type:
        filters["employment_type"] = payload.employment_type
    if payload.posted_within_days:
        filters["posted_within_days"] = payload.posted_within_days

    try:
        jobs = collect_jobs(payload.source, payload.query, payload.limit, **filters)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=f"Source unavailable: {exc}") from exc

    for job in jobs:
        upsert_job_posting(db, job)
    db.commit()

    # Apply salary filter post-fetch
    if payload.salary_min is not None:
        jobs = [j for j in jobs if j.salary_min is not None and j.salary_min >= payload.salary_min]
    if payload.salary_max is not None:
        jobs = [j for j in jobs if j.salary_max is not None and j.salary_max <= payload.salary_max]

    return JobSearchResponse(jobs=jobs)


@router.get("/jobs", response_model=JobSearchResponse)
def list_jobs(
    query: str = "",
    source: str = "company",
    limit: int = Query(default=20, ge=1, le=100),
    remote_only: bool = False,
    experience_level: str = "",
    posted_within_days: int | None = Query(default=None, ge=1, le=30),
) -> JobSearchResponse:
    """Live-scrape jobs from the given source (not from the warehouse DB)."""
    filters = {}
    if remote_only:
        filters["remote_only"] = True
    if experience_level:
        filters["experience_level"] = experience_level
    if posted_within_days:
        filters["posted_within_days"] = posted_within_days

    try:
        jobs = collect_jobs(source, query, limit, **filters)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=f"Source unavailable: {exc}") from exc

    return JobSearchResponse(jobs=jobs)


@router.post("/jobs/discover", response_model=JobDiscoveryResponse)
def discover_jobs(payload: JobDiscoveryRequest) -> JobDiscoveryResponse:
    """Retrieve one live set of jobs, then score that set and compute its analytics."""
    try:
        jobs = collect_jobs(
            payload.source, payload.query, payload.limit,
            posted_within_days=payload.posted_within_days,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    matches = {job.source_job_id: score_resume_match(payload.profile, job) for job in jobs}
    jobs.sort(key=lambda job: (matches[job.source_job_id].match_score, job.posted_at or date.min), reverse=True)
    return JobDiscoveryResponse(jobs=jobs, matches=matches, analytics=build_market_analytics(jobs, payload.profile))


@router.get("/jobs/db", response_model=JobSearchResponse)
def list_jobs_from_db(
    query: str = "",
    limit: int = 50,
    db: Session = Depends(get_db),
) -> JobSearchResponse:
    """
    Return jobs stored in the PostgreSQL warehouse.

    Unlike /jobs this does NOT hit external sources — reads only from DB.
    """
    from sqlalchemy import select
    from app.models.warehouse import FactJobPosting
    from app.schemas.jobs import WarehouseJobPosting

    stmt = select(FactJobPosting)
    if query:
        stmt = stmt.where(FactJobPosting.title.ilike(f"%{query}%"))
    stmt = stmt.limit(limit)

    rows = db.scalars(stmt).all()
    jobs = []
    for row in rows:
        try:
            jobs.append(
                WarehouseJobPosting(
                    source=row.source,
                    source_job_id=row.source_job_id,
                    url=row.url,
                    title=row.title,
                    company=row.company.name if row.company else "Unknown",
                    skills=[s.name for s in row.skills],
                    salary_min=row.salary_min,
                    salary_max=row.salary_max,
                    salary_currency=row.salary_currency,
                    location=row.location.city if row.location else None,
                    posted_at=row.posted_date.calendar_date if row.posted_date else None,
                    description=row.description,
                )
            )
        except Exception as exc:
            logger.warning("Skipping malformed DB row %d: %s", row.id, exc)

    return JobSearchResponse(jobs=jobs)


# ─── Resume ───────────────────────────────────────────────────────────────────

@router.post("/resume/parse-text", response_model=ResumeProfile)
def parse_resume_from_text(payload: ResumeParseRequest) -> ResumeProfile:
    """Parse a plain-text resume and return a structured candidate profile."""
    return parse_resume_text(payload.resume_text)


@router.post("/resume/upload", response_model=ResumeProfile)
async def upload_resume(file: UploadFile = File(...)) -> ResumeProfile:
    """Upload a PDF or plain-text resume and return a structured candidate profile."""
    content = await file.read()
    is_pdf = (
        (file.filename and file.filename.lower().endswith(".pdf"))
        or (file.content_type and "pdf" in file.content_type.lower())
    )
    try:
        if is_pdf:
            return parse_resume_pdf(content)
        return parse_resume_text(content.decode("utf-8", errors="ignore"))
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# ─── AI Matching ──────────────────────────────────────────────────────────────

@router.post("/match", response_model=MatchResponse)
async def match_resume(payload: ResumeMatchRequest, enrich: bool = True) -> MatchResponse:
    """
    Score a resume against a specific job posting.

    Uses local scoring first, then optionally enriches with OpenRouter AI.
    """
    profile = parse_resume_text(payload.resume_text)
    base_match = score_resume_match(profile, payload.job)
    if not enrich:
        return base_match
    return await enrich_match_with_openrouter(profile, payload.job, base_match)


@router.post("/match/summary", response_model=CareerSummary)
async def match_summary(payload: CareerSummaryRequest) -> CareerSummary:
    """Summarize locally scored postings with OpenRouter."""
    if not settings.openrouter_api_key:
        raise HTTPException(status_code=503, detail="Career summaries are unavailable until OpenRouter is configured.")
    try:
        return await generate_career_summary(payload)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            headers = {}
            if retry_after := exc.response.headers.get("Retry-After"):
                headers["Retry-After"] = retry_after
            raise HTTPException(429, "Career summary rate limit reached. Try again shortly.", headers=headers) from exc
        logger.warning("OpenRouter career summary returned HTTP %s", exc.response.status_code)
    except (httpx.RequestError, ValueError, KeyError, IndexError, TypeError) as exc:
        logger.warning("OpenRouter career summary failed: %s", type(exc).__name__)
    raise HTTPException(status_code=502, detail="Career summary unavailable. Try again shortly.")


# ─── Analytics ────────────────────────────────────────────────────────────────

@router.get("/analytics", response_model=AnalyticsResponse)
def analytics(
    query: str = "data",
    source: str = "company",
    limit: int = Query(default=50, ge=1, le=100),
) -> AnalyticsResponse:
    """Fetch live jobs and compute market analytics."""
    try:
        jobs = collect_jobs(source, query, limit)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return build_market_analytics(jobs)


@router.post("/analytics/profile", response_model=list[LearningRecommendation])
def profile_analytics(payload: ProfileAnalyticsRequest) -> list[LearningRecommendation]:
    """
    Generate personalized learning recommendations for a candidate profile
    based on skill gaps vs the provided job list.
    """
    return build_profile_recommendations(payload.profile, payload.jobs)
