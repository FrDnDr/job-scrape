# CareerLens — AI-Powered Job Intelligence Platform

CareerLens is an AI job-matching app built with FastAPI, PostgreSQL, and Next.js. It ingests live job postings into a PostgreSQL star schema and ranks listings against an uploaded or pasted résumé using scores based on skills, experience, and education. OpenRouter powers optional LLM fit assessments and career summaries.

- **Model output validation.** The API validates the model’s JSON with Pydantic and checks that recommended jobs, scores, and skill-gap counts match the scored listings. If validation fails, the dashboard keeps its ranked results and lets the user retry the summary. The single-job match endpoint falls back to its local score if AI enrichment fails.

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

### Use the dashboard

After starting the app with one of the setups below, open <http://localhost:3000>.

1. Upload a text-based PDF or TXT résumé, or paste your résumé text. Review the detected skills and confirm your years of experience.
2. Enter a role or keyword, select a job source and posting window, then click **Find matching jobs**. Company career boards work without a SerpApi key.
3. Open a listing to see its match score, strengths, and skill gaps. Click **Apply** to visit the original posting when a link is available.
4. With an AI provider configured, click **Generate AI summary** for application priorities and recurring skill gaps.

### Run without Docker

Use Python 3.12 or newer and Node.js 22.13+ or 24+. For optional AI features, copy `.env.example` to the root `.env` file and set `OPENROUTER_API_KEY`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn app.main:app --app-dir backend --port 8000
```

In a second terminal, run the dashboard from `frontend/`.

```bash
npm ci
npm run dev
```

Live search and résumé matching work without PostgreSQL. To use the warehouse, set a reachable `DATABASE_URL`.

For a local warehouse without Docker, run the following from the repository root. The first warehouse request creates the SQLite file in the ignored `.local/` directory.

```bash
mkdir -p .local
DATABASE_URL="sqlite:///$PWD/.local/job_intelligence.sqlite3" \
  .venv/bin/python -m uvicorn app.main:app --app-dir backend --port 8000
```

Check the warehouse at `http://localhost:8000/jobs/db?limit=1`. Hosted Vercel deployments need hosted database storage for persistent warehouse data.

### Run with Neon

With the CLI linked to your Neon branch, run `neon deploy --env .env` to apply [neon.ts](neon.ts) and refresh the connection variables. Keep `NEON_AUTH_COOKIE_SECRET` and `WAREHOUSE_FUNCTION_SECRET` in the ignored `.env` file. Generate separate random values for the two secrets. The Neon Function needs the same warehouse secret as the Next.js server.

Install dependencies in the repository root and in `frontend/`, then run `npm run build` from the root. Start FastAPI as shown above and run `npm --prefix frontend run start`. The **Account** page supports Neon sign-in and shows the live count of jobs already stored in the warehouse. The app uses the pooled database URL and retains the local SQLite option through a `DATABASE_URL` override.

On Vercel, configure the Neon runtime variables in the target environment before deploying. FastAPI uses `DATABASE_URL`, `NEON_AI_GATEWAY_BASE_URL`, and `NEON_AI_GATEWAY_TOKEN`. The Next.js account and warehouse routes use `DATABASE_URL`, `NEON_AUTH_BASE_URL`, `NEON_AUTH_COOKIE_SECRET`, `NEON_BRANCH_ID`, `NEON_FUNCTION_HOST_SUFFIX`, `WAREHOUSE_FUNCTION_SECRET`, `NEON_REALTIME_URL`, and `NEON_REALTIME_SECRET`. Enter secret values directly in Vercel.

### Prerequisites
- Docker + Docker Compose
- OpenRouter API key for optional AI features

### 1. Configure environment

```bash
cp .env.example .env
# Edit .env and set:
#   POSTGRES_PASSWORD=your_secure_password
#   OPENROUTER_API_KEY=your_key_here  # optional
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

Create or link one Vercel project with the repository root as its Root Directory and **Services** as its Framework Preset. For warehouse features, set `DATABASE_URL` in each Vercel environment you deploy to using a hosted PostgreSQL connection string. A localhost or Docker hostname is reachable only in local development. Redeploy after changing environment variables. Configure `OPENROUTER_API_KEY` to enable AI features.

The public Next.js service serves the dashboard at `/` and forwards supported `/api/*` requests to the internal FastAPI service. Vercel injects `BACKEND_URL` into the Next.js runtime. Leave `NEXT_PUBLIC_API_URL` unset on Vercel so the browser uses the same-origin API. The proxy excludes warehouse ingestion and FastAPI documentation.

For local testing, run `npx --yes vercel@latest dev --local` from the repository root. Request `/api/health` to check routing and FastAPI availability. Request `/api/jobs/db?limit=1` to check the warehouse connection separately.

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

CareerLens uses Neon AI Gateway when its URL and token are configured. The default Neon model is `gemini-3-flash`, which can be overridden with `NEON_AI_MODEL`. Generating summaries requires AI Gateway credits. When Neon AI variables are unset, CareerLens uses `OPENROUTER_API_KEY` and `OPENROUTER_MODEL`.

When you request a career summary, CareerLens sends the structured candidate profile, locally scored postings, and available market skill counts to the configured AI provider.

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
