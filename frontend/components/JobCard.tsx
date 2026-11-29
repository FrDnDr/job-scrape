"use client";

import type { WarehouseJobPosting } from "../lib/types";

const salaryNumber = new Intl.NumberFormat("en-US", { maximumFractionDigits: 20 });

export function formatSalary({ salary_min: min, salary_max: max, salary_currency }: WarehouseJobPosting): string {
  if (min == null && max == null) return "Salary undisclosed";
  const currency = salary_currency?.trim().toUpperCase();
  const prefix = currency === "PHP" ? "₱" : currency === "USD" ? "$" : currency ? `${currency} ` : "";
  const format = (amount: number) => prefix + salaryNumber.format(amount);
  if (min != null && max != null) return `${format(min)} – ${format(max)}`;
  return min != null ? `From ${format(min)}` : `Up to ${format(max!)}`;
}

export function descriptionExcerpt(description: string, maxLength = 180): string {
  const normalized = description.replace(/\s+/g, " ").trim();
  if (normalized.length <= maxLength) return normalized;
  return `${normalized.slice(0, maxLength).trimEnd()}...`;
}

export interface JobCardProps {
  job: WarehouseJobPosting;
  matchScore?: number;
  onClick: () => void;
}

export default function JobCard({ job, matchScore, onClick }: JobCardProps) {
  return (
    <button type="button" className="job-card" onClick={onClick} aria-haspopup="dialog">
      <span className="job-main">
        <span className="job-info">
          <strong>{job.title}</strong>
          <span className="job-card-salary">{formatSalary(job)}</span>
        </span>
      </span>

      <span className="job-card-description">
        {descriptionExcerpt(job.description || "No description available.")}
      </span>

      <span className="job-meta">
        <span>{job.company}</span>
        <span>{job.location ?? "Location not specified"}</span>
        {job.posted_at && <time dateTime={job.posted_at}>{job.posted_at}</time>}
        {matchScore !== undefined && (
          <strong className="match-badge">{matchScore}% match</strong>
        )}
      </span>

      <span className="skill-row">
        {job.skills.slice(0, 6).map((skill) => (
          <span key={skill} className="skill-chip">{skill}</span>
        ))}
        {job.skills.length > 6 && (
          <span className="skill-chip muted">+{job.skills.length - 6}</span>
        )}
      </span>
    </button>
  );
}
