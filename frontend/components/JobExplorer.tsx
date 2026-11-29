"use client";

import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { boardSearchUrl, JOB_SOURCES, postingWindowLabel } from "../lib/job-search";
import type { JobSource, MatchResponse, SearchPreferences, WarehouseJobPosting } from "../lib/types";
import JobCard, { formatSalary } from "./JobCard";
import JobSearchFields from "./JobSearchFields";

interface JobExplorerProps {
  jobs: WarehouseJobPosting[];
  matches: Record<string, MatchResponse>;
  search: SearchPreferences;
  onSearch: (search: SearchPreferences) => void;
  loading: boolean;
  error?: string;
  children?: ReactNode;
}

export default function JobExplorer({ jobs, matches, search, onSearch, loading, error, children }: JobExplorerProps) {
  const [draft, setDraft] = useState(search);
  const [sortBy, setSortBy] = useState<"match" | "newest">("match");
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);

  const jobKey = (job: WarehouseJobPosting) => `${job.source}:${job.source_job_id}`;
  const selected = jobs.find((job) => jobKey(job) === selectedKey);
  const match = selected && matches[selected.source_job_id];
  const boardUrl = boardSearchUrl(search);
  const sorted = sortBy === "newest"
    ? [...jobs].sort((a, b) => (b.posted_at ?? "").localeCompare(a.posted_at ?? ""))
    : jobs;

  useEffect(() => {
    if (selected && !dialog.current?.open) dialog.current?.showModal();
    if (!selected && dialog.current?.open) dialog.current.close();
  }, [selected]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSelectedKey(null);
    onSearch({ ...draft, query: draft.query.trim() });
  }

  return (
    <section className="panel job-panel">
      <div className="panel-header">
        <h2>Matching jobs</h2>
        {!loading && !error && <span>{jobs.length} listings · {postingWindowLabel(search.posted_within_days)}</span>}
      </div>
      <form className="job-search-form" onSubmit={submit}>
        <JobSearchFields value={draft} onChange={setDraft} />
        <div className="job-search-actions">
          <button className="primary" type="submit" disabled={loading}>
            {loading ? "Finding listings…" : "Search"}
          </button>
          {jobs.length > 0 && (
            <label className="field-label">
              Sort by
              <select className="select" value={sortBy} onChange={(event) => setSortBy(event.target.value as typeof sortBy)}>
                <option value="match">Best match</option>
                <option value="newest">Newest</option>
              </select>
            </label>
          )}
        </div>
      </form>

      {children}

      <div className="job-list">
        {loading ? (
          <p className="empty-state" role="status">Retrieving listings from {JOB_SOURCES[search.source]}…</p>
        ) : error ? (
          <div className="job-search-message">
            <p className="error-banner" role="alert">{error}</p>
            <button className="link-btn" onClick={() => onSearch(search)}>Retry search</button>
          </div>
        ) : sorted.length === 0 ? (
          <p className="empty-state" role="status">No dated listings match this search. Try a wider date range or a broader keyword.</p>
        ) : (
          sorted.map((job) => {
            const id = jobKey(job);
            return (
              <JobCard
                key={id}
                job={job}
                matchScore={matches[job.source_job_id]?.match_score}
                onClick={() => setSelectedKey(id)}
              />
            );
          })
        )}
      </div>
      {!loading && boardUrl && (
        <a className="apply-link job-board-link" href={boardUrl} target="_blank" rel="noreferrer">
          Search on {JOB_SOURCES[search.source]} ↗
        </a>
      )}

      <dialog
        className="job-detail"
        ref={dialog}
        aria-labelledby="job-detail-title"
        onClose={() => setSelectedKey(null)}
        onClick={(event) => {
          if (event.target === event.currentTarget) event.currentTarget.close();
        }}
      >
        {selected && (
          <div className="job-detail-content">
            <form method="dialog">
              <button className="close-btn" aria-label="Close job details">✕</button>
            </form>
            <div className="job-detail-source">{JOB_SOURCES[selected.source as JobSource] ?? selected.source}</div>
            <h2 id="job-detail-title">{selected.title}</h2>
            <p className="job-detail-company">{selected.company}</p>
            <p className="job-detail-location">{selected.location}</p>
            <p className="job-detail-salary">{formatSalary(selected)}</p>
            {match && (
              <section className="match-results" aria-label="Résumé match">
                <p><strong>{match.match_score}% match</strong> · {match.skill_overlap.toFixed(0)}% skill overlap</p>
                <div className="match-grid">
                  <div className="match-section strengths">
                    <h3>Strengths ({match.strengths.length})</h3>
                    <ul>{match.strengths.map((skill) => <li key={skill}>{skill}</li>)}</ul>
                  </div>
                  <div className="match-section gaps">
                    <h3>Skill gaps ({match.missing_skills.length})</h3>
                    <ul>{match.missing_skills.map((skill) => <li key={skill}>{skill}</li>)}</ul>
                  </div>
                </div>
                <p>{match.recommendation}</p>
              </section>
            )}
            {selected.url && <a className="apply-link" href={selected.url} target="_blank" rel="noreferrer">Apply ↗</a>}
            <div className="skill-row">
              {selected.skills.map((skill) => <span key={skill} className="skill-chip">{skill}</span>)}
            </div>
            <p className="job-detail-desc">{selected.description}</p>
          </div>
        )}
      </dialog>
    </section>
  );
}
