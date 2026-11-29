"use client";

import { useEffect, useState } from "react";
import { discoverJobs } from "../api";
import { postingWindowLabel } from "../job-search";
import type {
  AnalyticsResponse,
  JobDiscoveryResponse,
  MetricItem,
  ResumeProfile,
  SearchPreferences,
} from "../types";

const EMPTY_ANALYTICS: AnalyticsResponse = {
  top_skills: [],
  top_paying_skills: [],
  common_technologies: [],
  market_trends: [],
  learning_recommendations: [],
};

export function useDashboard(profile: ResumeProfile, initialSearch: SearchPreferences) {
  const [attempt, setAttempt] = useState({ id: 0, search: initialSearch });
  const [settled, setSettled] = useState<{
    id: number;
    result?: JobDiscoveryResponse;
    error?: string;
  } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    // Let the development-mode effect cleanup cancel before starting a scrape.
    queueMicrotask(() => {
      if (controller.signal.aborted) return;
      discoverJobs(profile, attempt.search, controller.signal)
        .then((result) => {
          if (!controller.signal.aborted) setSettled({ id: attempt.id, result });
        })
        .catch((error: Error) => {
          if (!controller.signal.aborted) {
            setSettled({
              id: attempt.id,
              error: error instanceof TypeError ? "Unable to connect to the job search API." : error.message || "The job search failed.",
            });
          }
        });
    });
    return () => controller.abort();
  }, [attempt, profile]);

  const current = settled?.id === attempt.id ? settled : null;
  const jobs = current?.result?.jobs ?? [];
  const matches = current?.result?.matches ?? {};
  const analytics = current?.result?.analytics ?? EMPTY_ANALYTICS;
  const bestMatch = jobs[0] ? matches[jobs[0].source_job_id] : undefined;
  const matchedSkills = bestMatch?.strengths.length ?? 0;
  const metrics: MetricItem[] = current?.result ? [
    { label: "Listings found", value: jobs.length.toLocaleString(), trend: postingWindowLabel(attempt.search.posted_within_days) },
    { label: "Best match", value: bestMatch ? `${bestMatch.match_score}%` : "—", trend: bestMatch ? jobs[0].title : "No match available" },
    { label: "Skill overlap", value: bestMatch ? `${bestMatch.skill_overlap.toFixed(0)}%` : "—", trend: bestMatch ? `${matchedSkills} matched skill${matchedSkills === 1 ? "" : "s"}` : "No match available" },
  ] : [];

  return {
    jobs,
    matches,
    analytics,
    loading: !current,
    error: current?.error,
    search: attempt.search,
    requestId: attempt.id,
    metrics,
    loadData: (search: SearchPreferences = attempt.search) => {
      setAttempt((previous) => ({ id: previous.id + 1, search }));
    },
  };
}
