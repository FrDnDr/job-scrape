import { JOB_SOURCES, POSTING_WINDOWS, postingWindowLabel } from "../lib/job-search";
import type { JobSource, PostingWindow, SearchPreferences } from "../lib/types";

export default function JobSearchFields({
  value, onChange,
}: {
  value: SearchPreferences;
  onChange: (search: SearchPreferences) => void;
}) {
  return (
    <div className="job-search-fields">
      <label className="field-label">
        Role or keyword
        <input
          className="select"
          maxLength={120}
          placeholder="e.g. Data analyst"
          value={value.query}
          onChange={(event) => onChange({ ...value, query: event.target.value })}
        />
      </label>
      <label className="field-label">
        Job source
        <select
          className="select"
          value={value.source}
          onChange={(event) => onChange({ ...value, source: event.target.value as JobSource })}
        >
          {Object.entries(JOB_SOURCES).map(([source, name]) => (
            <option key={source} value={source}>{name}</option>
          ))}
        </select>
      </label>
      <label className="field-label">
        Date posted
        <select
          className="select"
          value={value.posted_within_days}
          onChange={(event) => onChange({
            ...value,
            posted_within_days: Number(event.target.value) as PostingWindow,
          })}
        >
          {POSTING_WINDOWS.map((days) => (
            <option key={days} value={days}>{postingWindowLabel(days)}</option>
          ))}
        </select>
      </label>
    </div>
  );
}
