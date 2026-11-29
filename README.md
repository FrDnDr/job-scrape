# CareerLens — AI-Powered Job Intelligence Platform

A full-stack data engineering platform that continuously collects **real job postings** from supported job boards, processes and warehouses the data, analyzes labor market trends, and evaluates candidate-job compatibility using AI-powered resume matching.

> **No dummy data. No synthetic datasets.** All insights originate from live job data collected through configurable scraping pipelines.

---

## Architecture

```
Upload Resume (PDF)
       │
       ▼
Resume Processing          ←── app/preprocessing/resume_parser.py
       │
       ▼
Candidate Profile           ←── app/schemas/jobs.py → ResumeProfile
       │
       ▼
Job Collection Pipeline     ←── app/connectors/ (company boards and job search)
       │
       ▼
ETL Processing              ←── app/etl/pipeline.py (Extract→Transform→Load)
       │
       ▼
PostgreSQL Warehouse        ←── Star schema: dim_* + fact_job_posting
       │
       ▼
AI Matching Engine          ←── app/services/ai/matcher.py (OpenRouter)
       │
       ▼
Analytics Dashboard         ←── Next.js frontend + Recharts
```

---

## Module Map

| Module | Path | Purpose |
|---|---|---|
| Connectors | `backend/app/connectors/` | Company career boards, LinkedIn, JobStreet, Indeed, and OnlineJobs.ph |
| Preprocessing | `backend/app/preprocessing/` | HTML clean, skill normalization, feature vectors |
| ETL | `backend/app/etl/` | Standalone Extract→Transform→Load pipeline |
| Services/ETL | `backend/app/services/etl/` | Salary normalizer, skill extraction |
| Warehouse | `backend/app/services/warehouse.py` | PostgreSQL upsert logic |
| AI Matching | `backend/app/services/ai/matcher.py` | Resume scoring + OpenRouter enrichment |
| Analytics | `backend/app/services/analytics/market.py` | Market intelligence + learning recs |
| Resume | `backend/app/services/resume/parser.py` | PDF + text resume parsing |
| API | `backend/app/api/routes.py` | FastAPI endpoints |
| Frontend | `frontend/` | Next.js dashboard |

---

## Quick Start

### Run without Docker

Use Python 3.12 or newer and Node.js 22.13+ or 24+. Keep your OpenRouter key in the root `.env` file.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn app.main:app --app-dir backend --port 8000 --lifespan off
```

In a second terminal, run the dashboard from `frontend/`.

```bash
npm ci
npm run dev
```

Open http://localhost:3000. Add a résumé, confirm years of experience, and choose the last 24 hours, 7 days, 14 days, 21 days, or 30 days. The dashboard ranks real listings and offers an optional AI summary. With `--lifespan off`, live search and résumé matching work without PostgreSQL. To use the warehouse, set a reachable `DATABASE_URL` and start the API with its default lifespan.

### Prerequisites
- Docker + Docker Compose
- OpenRouter API key for career summaries

### 1. Configure environment

```bash
cp .env.example .env
# Edit .env and set:
#   OPENROUTER_API_KEY=your_key_here
#   POSTGRES_PASSWORD=your_secure_password
```

### 2. Start the platform

```bash
docker compose up --build
```

Services:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- PostgreSQL: localhost:5432

### 3. Run ETL manually (optional)

Inside the backend container:

```bash
# Collect postings from company career boards
docker compose exec backend python -m app.etl.pipeline --source company --query "data engineer" --limit 30

# Scrape OnlineJobs.ph
docker compose exec backend python -m app.etl.pipeline --source onlinejobs --query "python developer" --limit 20

# Remote only, senior level
docker compose exec backend python -m app.etl.pipeline \
  --source onlinejobs \
  --query "data engineer" \
  --limit 50 \
  --remote-only \
  --experience-level senior
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `GET` | `/sources` | List available job sources |
| `GET` | `/jobs` | Live-scrape jobs (not from DB) |
| `POST` | `/jobs/discover` | Fetch recent listings, rank them by résumé match, and compute market metrics |
| `GET` | `/jobs/db` | Jobs stored in PostgreSQL |
| `POST` | `/ingest` | Scrape + persist to warehouse |
| `POST` | `/resume/upload` | Upload PDF resume → profile |
| `POST` | `/resume/parse-text` | Parse text resume → profile |
| `POST` | `/match` | AI resume-to-job matching |
| `POST` | `/match/summary` | Generate a career summary from scored postings |
| `GET` | `/analytics` | Market intelligence analytics |
| `POST` | `/analytics/profile` | Personalized learning recommendations |

Full interactive docs at http://localhost:8000/docs

## Deploy with Vercel Services

Create or link one Vercel project with the repository root as its Root Directory and **Services** as its Framework Preset. Set `DATABASE_URL` in the Vercel project to a reachable PostgreSQL connection using the `postgresql+psycopg://` scheme. Configure `OPENROUTER_API_KEY` to enable AI features.

The public Next.js service serves the dashboard at `/` and forwards supported `/api/*` requests to the internal FastAPI service. Vercel injects `BACKEND_URL` into the Next.js runtime. Leave `NEXT_PUBLIC_API_URL` unset on Vercel so the browser uses the same-origin API. The proxy excludes warehouse ingestion and FastAPI documentation.

For local testing, run `npx --yes vercel@latest dev --local` from the repository root with a reachable local database configured through `DATABASE_URL`. Open the URL printed by the CLI and request `/api/health` to check both services.

The **Vercel Services** GitHub Actions workflow runs tests and a frontend build on pull requests. Add `VERCEL_TOKEN`, `VERCEL_ORG_ID`, and `VERCEL_PROJECT_ID` as GitHub Actions secrets to enable deployments. Once the workflow exists on the default branch, run it manually for a preview. Production runs require the production input and the `master` branch.

---

## Data Warehouse Schema

```sql
-- Dimensions
dim_company     (id, name, website)
dim_skill       (id, name, category)
dim_location    (id, country, region, city, remote_type)
dim_job_role    (id, title_normalized, role_family, seniority)
dim_date        (id, calendar_date, year, month, day, week)

-- Facts
fact_job_posting   (id, source, source_job_id, title, description,
                    salary_min, salary_max, salary_currency,
                    company_id, location_id, job_role_id, posted_date_id)
fact_resume_match  (id, job_posting_id, candidate_name,
                    match_score, strengths, missing_skills, recommendation)
```

---

## AI Matching Formula

| Signal | Weight |
|---|---|
| Skill coverage | 60% |
| Experience years | 25% |
| Education level | 15% |

CareerLens uses OpenRouter Chat Completions with `google/gemma-4-26b-a4b-it:free` by default. Set `OPENROUTER_API_KEY` in `.env` to enable **Generate AI summary** on the dashboard. `OPENROUTER_MODEL` overrides the default.

CareerLens scores the current search results locally and sends the structured candidate profile, scored postings, and available market skill counts to OpenRouter. The API validates the six-section JSON response, including job identities, scores, and recurring gap counts. The selected job's local score is available even when the summary request fails.

---

## Supported Sources

| Source | Key | Status |
|---|---|---|
| Company career boards | `company` | Public Ashby feeds from Notion, Linear, and Ramp by default |
| LinkedIn | `linkedin` | In-app search requires `SERPAPI_API_KEY` |
| JobStreet | `jobstreet` | In-app search requires `SERPAPI_API_KEY` |
| Indeed | `indeed` | In-app search requires `SERPAPI_API_KEY` |
| OnlineJobs.ph | `onlinejobs` | Public HTML listings |

Set `COMPANY_JOB_BOARDS` to a comma-separated list of Ashby board slugs and display names, such as `notion:Notion,linear:Linear`. LinkedIn, JobStreet, and Indeed searches use SerpApi’s Google Jobs results for the Philippines and keep listings with links to the selected board. They can consume SerpApi search credits. Direct search links are available from the dashboard for those boards. The date filter excludes postings with missing or ambiguous dates.

---

## Technology Stack

**Backend:** Python 3.12, FastAPI, SQLAlchemy, psycopg3, pypdf, BeautifulSoup4, and httpx
**Database:** PostgreSQL 16 (star schema)  
**AI:** OpenRouter (Google Gemma 4 26B A4B)<br>
**Frontend:** Next.js 16, React 19, TypeScript, and Recharts
**Infrastructure:** Docker Compose  
