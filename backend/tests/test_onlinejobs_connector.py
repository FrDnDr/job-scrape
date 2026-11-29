import unittest
from datetime import date, timedelta
from unittest.mock import patch

from app.connectors.onlinejobs import OnlineJobsConnector


class FakeResponse:
    def __init__(self, text: str) -> None:
        self.text = text


class RecordingOnlineJobsConnector(OnlineJobsConnector):
    rate_limit_seconds = 0

    def __init__(self, html: str) -> None:
        self.html = html
        self.requests: list[tuple[str, dict]] = []

    def _get_with_retry(self, url: str, *, headers=None, params=None):
        self.requests.append((url, params or {}))
        return FakeResponse(self.html)


LISTING_HTML = """
<html>
  <body>
    <div class="job-post-details">
      <h4><a href="/jobseekers/job/98765">Senior Python Developer</a></h4>
      <div class="job-salary">PHP 90,000 - 120,000 / month</div>
      <div class="job-description">
        Build Django APIs, automate reports, and maintain PostgreSQL pipelines.
      </div>
      <div class="job-meta">
        <span>Full Time</span>
        <span>Posted on Jan 15, 2026</span>
      </div>
      <div class="job-tags">
        <span class="skill-tag">Python</span>
        <span class="skill-tag">Django</span>
      </div>
    </div>
  </body>
</html>
"""


class OnlineJobsConnectorTests(unittest.TestCase):
    def test_fetch_uses_onlinejobs_search_params_without_employment_filter(self) -> None:
        connector = RecordingOnlineJobsConnector(LISTING_HTML)

        jobs = connector.fetch("python developer", limit=1)

        self.assertEqual(len(jobs), 1)
        self.assertEqual(connector.requests[0][0], connector.base_url)
        self.assertEqual(
            connector.requests[0][1],
            {
                "jobkeyword": "python developer",
                "skill_tags": "",
                "gig": "on",
                "partTime": "on",
                "fullTime": "on",
                "isFromJobsearchForm": "1",
            },
        )

    def test_fetch_maps_employment_filters_to_onlinejobs_params(self) -> None:
        cases = [
            ("full-time", {"fullTime": "on"}),
            ("part-time", {"partTime": "on"}),
            ("contract", {"gig": "on"}),
            ("freelance", {"gig": "on"}),
        ]

        for employment_type, expected_enabled in cases:
            with self.subTest(employment_type=employment_type):
                connector = RecordingOnlineJobsConnector(LISTING_HTML)

                jobs = connector.fetch("assistant", limit=1, employment_type=employment_type)

                self.assertEqual(len(jobs), 1)
                params = connector.requests[0][1]
                self.assertEqual(params["jobkeyword"], "assistant")
                self.assertEqual(params["skill_tags"], "")
                self.assertEqual(params["isFromJobsearchForm"], "1")
                self.assertEqual(
                    {k: v for k, v in params.items() if k in {"gig", "partTime", "fullTime"}},
                    expected_enabled,
                )

    def test_fetch_uses_path_pagination_with_same_search_params(self) -> None:
        connector = RecordingOnlineJobsConnector(LISTING_HTML)
        fetch = connector._get_with_retry

        def fetch_pages(url, **kwargs):
            response = fetch(url, **kwargs)
            if url.endswith("/2"):
                response.text += LISTING_HTML.replace("98765", "98766")
            return response

        with patch.object(connector, "_get_with_retry", side_effect=fetch_pages):
            jobs = connector.fetch("bookkeeper", limit=2)

        self.assertEqual([job.source_job_id for job in jobs], ["98765", "98766"])
        self.assertEqual(connector.requests[0][0], connector.base_url)
        self.assertEqual(connector.requests[1][0], f"{connector.base_url}/2")
        self.assertNotIn("page", connector.requests[1][1])
        self.assertEqual(connector.requests[1][1]["jobkeyword"], "bookkeeper")

    def test_parse_page_extracts_listing_details(self) -> None:
        connector = OnlineJobsConnector()

        jobs = connector._parse_page(LISTING_HTML, "python")

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].source_job_id, "98765")
        self.assertEqual(jobs[0].title, "Senior Python Developer")
        self.assertEqual(jobs[0].url, "https://www.onlinejobs.ph/jobseekers/job/98765")
        self.assertEqual(jobs[0].salary, "PHP 90,000 - 120,000 / month")
        self.assertIn("Build Django APIs", jobs[0].description)
        self.assertIn("Full Time", jobs[0].description)
        self.assertEqual(jobs[0].skills, ["Python", "Django"])
        self.assertEqual(jobs[0].posted_at, date(2026, 1, 15))

    def test_fetch_reads_first_page_wrapped_cards_and_iso_posting_dates(self) -> None:
        today = date.today()
        html = f"""
        <div class="results">
          <a href="/jobseekers/job/data-analyst-1772617">
            <div class="jobpost-cat-box latest-job-post">
              <h4>Data Analyst</h4>
              <span class="badge full-time">Full Time</span>
              <p>Posted on {today.isoformat()} 10:25:44</p>
              <div class="desc">Build reporting dashboards with SQL.
                <a href="/jobseekers/job/data-analyst-1772617">See More</a>
              </div>
            </div>
          </a>
        </div>
        """
        connector = RecordingOnlineJobsConnector(html)
        jobs = connector.fetch("data analyst", limit=1, posted_since=today)

        self.assertEqual(len(connector.requests), 1)
        self.assertEqual([job.source_job_id for job in jobs], ["1772617"])
        self.assertEqual(jobs[0].title, "Data Analyst")
        self.assertEqual(jobs[0].posted_at, today)
        self.assertEqual(jobs[0].posted_timestamp.utcoffset(), timedelta(hours=8))
        self.assertIn("SQL", jobs[0].description)


if __name__ == "__main__":
    unittest.main()
