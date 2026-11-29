import { JOB_SOURCES, postingWindowLabel } from "../lib/job-search";
import type { AnalyticsResponse, SearchPreferences } from "../lib/types";

interface MarketIntelProps {
  skills: AnalyticsResponse["top_skills"];
  search: SearchPreferences;
  listingCount: number;
  loading: boolean;
  searchFailed: boolean;
}

export default function MarketIntel({ skills, search, listingCount, loading, searchFailed }: MarketIntelProps) {
  return (
    <section className="panel market-panel" id="market" aria-labelledby="search-insights-heading">
      <h2 id="search-insights-heading">Search insights</h2>
      <p className="insight-scope">
        {JOB_SOURCES[search.source]} · {postingWindowLabel(search.posted_within_days)}
        {search.query && <> · {search.query}</>}
      </p>
      {loading ? (
        <p>Waiting for search results…</p>
      ) : searchFailed ? (
        <p>Search insights are unavailable. Retry the job search to load them.</p>
      ) : listingCount === 0 ? (
        <p>No listings matched this search.</p>
      ) : skills.length === 0 ? (
        <p>No skills were identified in the {listingCount} returned listings.</p>
      ) : (
        <>
          <p>Most common skills in {listingCount} {listingCount === 1 ? "listing" : "listings"}</p>
          <ul className="insight-skills">
            {skills.map(({ skill, count }) => (
              <li key={skill}>
                <span>{skill}</span>
                <strong>{count} {count === 1 ? "listing" : "listings"}</strong>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
