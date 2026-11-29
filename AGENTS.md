# Repository Guidelines

## Project Structure

CareerLens collects job postings, stores them in PostgreSQL, and provides market analytics and résumé matching through a Next.js dashboard.

- `backend/app/` contains the FastAPI entry point (`main.py`), routes (`api/routes.py`), and Pydantic schemas (`schemas/jobs.py`). Source adapters live in `connectors/`, with transformation and ingestion code in `preprocessing/`, `etl/`, and `services/`.
- `frontend/app/` contains Next.js routes and global styles. Put dashboard components in `frontend/components/`, component CSS in `frontend/styles/components/`, and API code, types, and hooks in `frontend/lib/`.
- `backend/tests/` holds regression tests. `scripts/init.sql` initializes the local warehouse. See `docs/` for architecture, API, and data-model references.

## Build, Test, and Development Commands

- Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD`. Run `docker compose up --build` from the root to start PostgreSQL, the API on port 8000, and the dashboard on port 3000. Use `docker compose config --quiet` to validate changes to Compose.
- Run `cd backend && python -m pip install -r requirements.txt` in a Python 3.12 virtual environment. From `backend/`, run `python -m unittest discover -s tests -v` or `python -m pytest`.
- Run `npm ci` in `frontend/` to install dependencies. Use `npm run dev` for the development server and `npm run build` to check the production build.

## Coding Style and Tests

Use four spaces and `snake_case` for Python functions and modules. Follow the existing type hints. Use two spaces for TypeScript, PascalCase for React components, and camelCase for helpers and hooks. Keep frontend API types aligned with backend schemas. The frontend declares ESLint and a `next lint` script. Use the production build to check strict TypeScript.

Name backend test files `test_*.py` and test methods `test_*`. Use local HTML fixtures or test doubles for scraper regressions. The repository sets no numeric coverage threshold.

## Commits and Pull Requests

Use a short, descriptive subject. History includes `fix:` and `feat:` prefixes alongside plain imperative subjects. In pull requests, describe behavior changes and checks run, link relevant issues, and include screenshots for visible dashboard changes. Keep credentials in the ignored `.env` file.
