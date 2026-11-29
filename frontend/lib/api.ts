// ─── API client — CareerLens backend (FastAPI) ────────────────────────────────

import type {
  AnalyticsResponse,
  CareerSummary,
  IngestionRequest,
  JobDiscoveryResponse,
  JobSearchResponse,
  LearningRecommendation,
  MatchResponse,
  ResumeProfile,
  SearchPreferences,
  SourcesResponse,
  WarehouseJobPosting,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `Request failed (${res.status}).`);
  }
  return res.json() as Promise<T>;
}

// GET /sources
export function fetchSources(): Promise<SourcesResponse> {
  return request("/sources");
}

// GET /jobs?query=…&source=…&limit=…&remote_only=…&experience_level=…
export function fetchJobs(
  query = "",
  source = "company",
  limit = 20,
  remoteOnly = false,
  experienceLevel = "",
): Promise<JobSearchResponse> {
  const params = new URLSearchParams({
    query,
    source,
    limit: String(limit),
    remote_only: String(remoteOnly),
    ...(experienceLevel ? { experience_level: experienceLevel } : {}),
  });
  return request(`/jobs?${params}`);
}

export function discoverJobs(profile: ResumeProfile, search: SearchPreferences, signal?: AbortSignal): Promise<JobDiscoveryResponse> {
  const { skills, technologies, years_experience, education_level } = profile;
  return request("/jobs/discover", {
    method: "POST",
    signal,
    body: JSON.stringify({
      ...search,
      limit: 40,
      profile: { skills, technologies, years_experience, education_level },
    }),
  });
}

// GET /jobs/db?query=…&limit=…  (warehouse DB, not live-scraped)
export function fetchJobsFromDb(query = "", limit = 50): Promise<JobSearchResponse> {
  const params = new URLSearchParams({ query, limit: String(limit) });
  return request(`/jobs/db?${params}`);
}

// POST /ingest
export function ingestJobs(payload: IngestionRequest): Promise<JobSearchResponse> {
  return request("/ingest", { method: "POST", body: JSON.stringify(payload) });
}

// GET /analytics?query=…&source=…&limit=…
export function fetchAnalytics(
  query = "data",
  source = "company",
  limit = 50,
): Promise<AnalyticsResponse> {
  const params = new URLSearchParams({ query, source, limit: String(limit) });
  return request(`/analytics?${params}`);
}

// POST /resume/parse-text
export function parseResumeText(resume_text: string): Promise<ResumeProfile> {
  return request("/resume/parse-text", {
    method: "POST",
    body: JSON.stringify({ resume_text }),
  });
}

// POST /resume/upload (multipart)
export async function uploadResumePdf(file: File): Promise<ResumeProfile> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/resume/upload`, { method: "POST", body: form });
  if (!res.ok) {
    const detail = await res.text().catch(() => res.statusText);
    throw new Error(`Upload failed (${res.status}): ${detail || "backend unreachable"}`);
  }
  return res.json() as Promise<ResumeProfile>;
}

// POST /match
export function matchResumeToJob(
  resume_text: string,
  job: WarehouseJobPosting,
): Promise<MatchResponse> {
  return request("/match?enrich=false", {
    method: "POST",
    body: JSON.stringify({ resume_text, job }),
  });
}

export function fetchCareerSummary(
  profile: ResumeProfile,
  jobs: WarehouseJobPosting[],
  topSkills: AnalyticsResponse["top_skills"],
  signal?: AbortSignal,
): Promise<CareerSummary> {
  const { skills, technologies, years_experience, education_level } = profile;
  const marketSnapshot = topSkills.flatMap(({ skill, count }) =>
    typeof skill === "string" && typeof count === "number" ? [{ skill, count }] : [],
  );
  return request("/match/summary", {
    method: "POST",
    signal,
    body: JSON.stringify({
      profile: { skills, technologies, years_experience, education_level },
      jobs,
      market_snapshot: marketSnapshot,
    }),
  });
}

// POST /analytics/profile
export function fetchProfileRecommendations(
  profile: ResumeProfile,
  jobs: WarehouseJobPosting[],
): Promise<LearningRecommendation[]> {
  return request("/analytics/profile", {
    method: "POST",
    body: JSON.stringify({ profile, jobs }),
  });
}
