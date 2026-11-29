"use client";

import { useEffect, useRef, useState } from "react";
import { fetchCareerSummary } from "../lib/api";
import type {
  AnalyticsResponse,
  CareerSummary,
  ResumeProfile,
  WarehouseJobPosting,
} from "../lib/types";
import CareerSummaryReport from "./CareerSummaryReport";

interface CareerSummaryActionProps {
  profile: ResumeProfile;
  jobs: WarehouseJobPosting[];
  topSkills: AnalyticsResponse["top_skills"];
}

export default function CareerSummaryAction({ profile, jobs, topSkills }: CareerSummaryActionProps) {
  const [summary, setSummary] = useState<CareerSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const request = useRef<AbortController | null>(null);

  useEffect(() => () => request.current?.abort(), []);

  async function summarize() {
    if (!jobs.length || loading) return;
    const controller = new AbortController();
    request.current = controller;
    setLoading(true);
    setError("");
    try {
      const report = await fetchCareerSummary(profile, jobs, topSkills, controller.signal);
      if (!controller.signal.aborted) setSummary(report);
    } catch (error) {
      if (!controller.signal.aborted) {
        setError(error instanceof Error ? error.message : "Career summary is unavailable.");
      }
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  return (
    <div className="career-summary-action">
      {summary ? (
        <details open>
          <summary>AI summary</summary>
          <CareerSummaryReport report={summary} />
        </details>
      ) : (
        <button className="primary" onClick={summarize} disabled={loading}>
          {loading ? "Generating summary…" : error ? "Retry AI summary" : "Generate AI summary"}
        </button>
      )}
      <span className="career-summary-status" role="status">
        {loading ? "Generating AI summary." : summary ? "AI summary ready." : ""}
      </span>
      {error && <p role="alert" className="error-banner">{error}</p>}
    </div>
  );
}
