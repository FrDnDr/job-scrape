import type { JobSource, PostingWindow, SearchPreferences } from "./types";

export const JOB_SOURCES: Record<JobSource, string> = {
  company: "Company boards",
  linkedin: "LinkedIn",
  jobstreet: "JobStreet",
  indeed: "Indeed",
  onlinejobs: "OnlineJobs.ph",
};

export const POSTING_WINDOWS: PostingWindow[] = [1, 7, 14, 21, 30];

export function postingWindowLabel(days: PostingWindow): string {
  return days === 1 ? "Last 24 hours" : `Last ${days} days`;
}

export const DEFAULT_SEARCH: SearchPreferences = {
  source: "company",
  query: "",
  posted_within_days: 14,
};

export function boardSearchUrl({ source, query }: SearchPreferences): string | null {
  const keyword = encodeURIComponent(query.trim());
  switch (source) {
    case "linkedin":
      return `https://www.linkedin.com/jobs/search/?keywords=${keyword}&location=Philippines`;
    case "jobstreet":
      return `https://ph.jobstreet.com/${keyword ? `${keyword.replace(/%20/g, "-")}-jobs` : "jobs"}`;
    case "indeed":
      return `https://ph.indeed.com/jobs?q=${keyword}`;
    case "onlinejobs":
      return `https://www.onlinejobs.ph/jobseekers/jobsearch?jobkeyword=${keyword}`;
    default:
      return null;
  }
}
