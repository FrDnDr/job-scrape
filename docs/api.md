# API Contract

Base URL:

```text
http://localhost:8000
```

## Health

`GET /health`

Returns service status.

## Ingest Jobs

`POST /ingest`

```json
{
  "source": "company",
  "query": "data engineer",
  "limit": 20
}
```

Fetches jobs from a source, normalizes them, stores them in PostgreSQL, and returns the normalized postings.

Supported sources are `company`, `linkedin`, `jobstreet`, `indeed`, and `onlinejobs`. Call `GET /sources` for configuration status.

## Live job search

`GET /jobs?source=company&query=data&limit=20&posted_within_days=14`

Returns normalized live jobs without writing to the database.

## Onboarding results

`POST /jobs/discover`

```json
{
  "source": "company",
  "query": "data analyst",
  "posted_within_days": 14,
  "profile": {
    "skills": ["python", "sql"],
    "technologies": ["python", "sql"],
    "years_experience": 3
  }
}
```

The supported windows are the last 24 hours (`posted_within_days: 1`), 7 days, 14 days, 21 days, and 30 days. The 24-hour filter requires a timestamp or a sub-day posting age from the source. OnlineJobs.ph listing times without a timezone are interpreted as Philippine time.

The response contains `jobs` in match order, `matches` keyed by source job ID, and `analytics` from those same listings. The dashboard calls `POST /match/summary` only when the user requests an AI summary.

## Resume Parse

`POST /resume/parse-text`

```json
{
  "resume_text": "Jane Candidate\nPython SQL PostgreSQL\n3 years experience"
}
```

Accepts resume text and returns:

```json
{
  "candidate_name": "Jane Candidate",
  "skills": ["python", "sql"],
  "technologies": ["python", "sql"],
  "years_experience": 3
}
```

## Resume Upload

`POST /resume/upload`

Accepts `.pdf` or text files as multipart form data.

## Match

`POST /match`

```json
{
  "resume_text": "Jane Candidate\nPython SQL PostgreSQL\n3 years experience",
  "job": {
    "source": "company",
    "source_job_id": "example:data-engineer-001",
    "url": "https://example.com/jobs/data-engineer",
    "title": "Data Engineer",
    "company": "Northstar Analytics",
    "skills": ["python", "sql", "postgresql", "airflow"],
    "salary_min": 80000,
    "salary_max": 120000,
    "salary_currency": "USD",
    "location": "Remote",
    "posted_at": null,
    "description": "Build ETL pipelines."
  }
}
```

Returns match score, strengths, missing skills, and recommendation.

## Analytics

`GET /analytics?query=data&limit=50`

Returns top skills, top-paying skills, common technologies, and trend buckets.
