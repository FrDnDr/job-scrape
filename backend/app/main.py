from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import settings


app = FastAPI(
    title="CareerLens — AI-Powered Job Intelligence Platform",
    version="1.0.0",
    description=(
        "Modular job ingestion, ETL, analytics, and AI resume matching platform. "
        "Real job data only — no synthetic datasets."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes mounted at root — no /api prefix (frontend calls /jobs, /analytics, etc.)
app.include_router(router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "platform": "CareerLens"}
