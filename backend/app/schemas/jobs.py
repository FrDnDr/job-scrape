"""
jobs.py — Pydantic schemas for CareerLens data models.

Matches backend models to frontend TypeScript types in lib/types.ts.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

JobSource = Literal["company", "linkedin", "jobstreet", "indeed", "onlinejobs"]
PostingWindow = Literal[1, 7, 14, 21, 30]


# ─── Raw ingestion ────────────────────────────────────────────────────────────

class RawJobPosting(BaseModel):
    source: str
    source_job_id: str
    url: str | None = None
    title: str
    company: str
    skills: list[str] = Field(default_factory=list)
    salary: str | None = None
    location: str | None = None
    posted_at: date | None = None
    posted_timestamp: datetime | None = None
    description: str


# ─── Warehouse / ETL output ───────────────────────────────────────────────────

class WarehouseJobPosting(BaseModel):
    source: str
    source_job_id: str
    url: str | None = None
    title: str
    company: str
    skills: list[str]
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    location: str | None = None
    posted_at: date | None = None
    description: str


# ─── API request/response models ─────────────────────────────────────────────

class JobSearchResponse(BaseModel):
    jobs: list[WarehouseJobPosting]
    total: int = 0

    def model_post_init(self, __context) -> None:
        if self.total == 0:
            object.__setattr__(self, "total", len(self.jobs))


class JobSearchRequest(BaseModel):
    source: JobSource = Field(
        default="company",
        description="Job board source to scrape from.",
    )
    query: str = Field(default="", max_length=120, description="Keyword search query.")
    limit: int = Field(default=20, ge=1, le=100)
    posted_within_days: PostingWindow | None = None


class IngestionRequest(JobSearchRequest):
    # Scraping filters
    remote_only: bool = Field(default=False, description="Return remote jobs only.")
    experience_level: Literal["", "junior", "mid", "senior"] = Field(
        default="",
        description="Filter by seniority level.",
    )
    employment_type: Literal["", "full-time", "part-time", "contract", "freelance"] = Field(
        default="",
        description="Filter by employment type.",
    )
    salary_min: float | None = Field(default=None, description="Minimum salary filter.")
    salary_max: float | None = Field(default=None, description="Maximum salary filter.")


# ─── Resume ───────────────────────────────────────────────────────────────────

class ResumeMatchRequest(BaseModel):
    resume_text: str
    job: WarehouseJobPosting


class ResumeParseRequest(BaseModel):
    resume_text: str


class ResumeProfile(BaseModel):
    candidate_name: str | None = None
    resume_text: str = ""
    skills: list[str]
    technologies: list[str]
    years_experience: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    education_level: str | None = None   # e.g. "Bachelor's", "Master's", "PhD"


# ─── AI Matching ──────────────────────────────────────────────────────────────

class MatchResponse(BaseModel):
    match_score: int                     # 0–100
    strengths: list[str]
    missing_skills: list[str]
    recommendation: str
    skill_overlap: float = 0.0           # percentage of job skills covered


class MarketSkill(BaseModel):
    skill: str
    count: int = Field(ge=1)


class CareerSummaryRequest(BaseModel):
    profile: ResumeProfile
    jobs: list[WarehouseJobPosting] = Field(min_length=1, max_length=100)
    market_snapshot: list[MarketSkill] = Field(default_factory=list, max_length=10)


class SummarySection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True, str_min_length=1)


class SummaryTitle(SummarySection):
    title: str
    fit: Literal["Strong", "Good", "Stretch"]
    reason: str


class SummaryPriority(SummarySection):
    rank: int = Field(ge=1, le=5)
    action: str
    why: str


class SummaryJob(SummarySection):
    job_title: str
    company: str
    match_score: int = Field(ge=0, le=100)
    action: Literal["Apply now", "Tailor resume then apply", "Skip for now"]
    reason: str


class SummaryGap(SummarySection):
    skill: str
    severity: Literal["Critical", "Important", "Nice-to-have"]
    seen_in: str


class SummaryImprovement(SummarySection):
    area: str
    action: str
    effort: str


class CareerSummary(SummarySection):
    titles_to_apply: list[SummaryTitle] = Field(max_length=5)
    priorities: list[SummaryPriority] = Field(max_length=5)
    jobs_to_apply: list[SummaryJob] = Field(max_length=8)
    gaps: list[SummaryGap] = Field(max_length=6)
    improvements: list[SummaryImprovement] = Field(max_length=5)
    verdict: str


class LearningRecommendation(BaseModel):
    skill: str
    priority: Literal["High", "Medium", "Low"]
    effort: str                          # e.g. "2 weeks"
    resources: list[str] = Field(default_factory=list)


# ─── Analytics ───────────────────────────────────────────────────────────────

class AnalyticsResponse(BaseModel):
    top_skills: list[dict]
    top_paying_skills: list[dict]
    common_technologies: list[dict]
    market_trends: list[dict]
    learning_recommendations: list[LearningRecommendation] = Field(default_factory=list)


class ProfileAnalyticsRequest(BaseModel):
    profile: ResumeProfile
    jobs: list[WarehouseJobPosting]


class JobDiscoveryRequest(JobSearchRequest):
    profile: ResumeProfile
    posted_within_days: PostingWindow = 14


class JobDiscoveryResponse(JobSearchResponse):
    matches: dict[str, MatchResponse]
    analytics: AnalyticsResponse
