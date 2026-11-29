import type { CareerSummary } from "../lib/types";

export default function CareerSummaryReport({ report }: { report: CareerSummary }) {
  return (
    <section className="career-summary" aria-labelledby="career-summary-heading">
      <h3 id="career-summary-heading">Career summary</h3>
      <p>{report.verdict}</p>

      {report.titles_to_apply.length > 0 && (
        <div>
          <h4>Roles to target</h4>
          <ul>
            {report.titles_to_apply.map(({ title, fit, reason }) => (
              <li key={title}><strong>{title} · {fit}</strong><p>{reason}</p></li>
            ))}
          </ul>
        </div>
      )}

      {report.priorities.length > 0 && (
        <div>
          <h4>This week’s priorities</h4>
          <ol>
            {report.priorities.map(({ rank, action, why }) => (
              <li key={rank}><strong>{action}</strong><p>{why}</p></li>
            ))}
          </ol>
        </div>
      )}

      {report.jobs_to_apply.length > 0 && (
        <div>
          <h4>Job recommendations</h4>
          <ul>
            {report.jobs_to_apply.map(({ job_title, company, match_score, action, reason }, index) => (
              <li key={index}>
                <strong>{job_title} at {company} · {match_score}%</strong>
                <p>{action}. {reason}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {report.gaps.length > 0 && (
        <div>
          <h4>Recurring skill gaps</h4>
          <ul>
            {report.gaps.map(({ skill, severity, seen_in }) => (
              <li key={skill}><strong>{skill} · {severity}</strong><p>{seen_in}</p></li>
            ))}
          </ul>
        </div>
      )}

      {report.improvements.length > 0 && (
        <div>
          <h4>Improvements</h4>
          <ul>
            {report.improvements.map(({ area, action, effort }, index) => (
              <li key={index}><strong>{area} · {effort}</strong><p>{action}</p></li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
