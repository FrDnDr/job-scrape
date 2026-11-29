import unittest
from datetime import UTC, date, datetime, timedelta
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import router
from app.connectors.company import CompanyConnector
from app.connectors.search_board import SearchBoardConnector
from app.core.config import settings


class JobDiscoveryTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        self.today = date.today()
        self.profile = {"skills": ["python", "sql"], "technologies": ["python"], "years_experience": 3}

    def test_discovery_filters_before_limit_and_ranks_one_set_of_listings(self):
        def posting(job_id, days, description, **options):
            return {
                "id": job_id,
                "title": f"Analyst {job_id}",
                "publishedAt": None if days is None else str(self.today - timedelta(days=days)),
                "descriptionPlain": description,
                "jobUrl": f"https://jobs.ashbyhq.com/fixture/{job_id}",
                "isListed": True,
                **options,
            }

        feed = [
            posting("old", 8, "Python and SQL"),
            posting("undated", None, "Python and SQL"),
            posting("future", -1, "Python and SQL"),
            posting("unlisted", 0, "Python and SQL", isListed=False),
            posting("stretch", 1, "Requires at least 10 years of experience and Docker."),
            posting("strong", 7, "Requires at least 3 years of experience with Python and SQL."),
        ]
        with patch.object(settings, "company_job_boards", "fixture:Fixture Labs"), patch.object(
            CompanyConnector, "_fetch_board", return_value=feed,
        ) as fetch:
            response = self.client.post("/jobs/discover", json={
                "profile": self.profile, "query": "analyst", "limit": 2, "posted_within_days": 7,
            })

        self.assertEqual(response.status_code, 200, response.text)
        fetch.assert_called_once_with(("fixture", "Fixture Labs"))
        data = response.json()
        self.assertEqual([job["title"] for job in data["jobs"]], ["Analyst strong", "Analyst stretch"])
        self.assertGreater(data["matches"]["fixture:strong"]["match_score"], data["matches"]["fixture:stretch"]["match_score"])
        self.assertEqual(data["matches"]["fixture:strong"]["strengths"], ["python", "sql"])
        self.assertEqual(sum(item["job_count"] for item in data["analytics"]["market_trends"]), 2)

    def test_offline_board_reports_configuration_error_without_fabricated_jobs(self):
        with patch.object(settings, "serpapi_api_key", ""):
            response = self.client.post("/jobs/discover", json={"source": "linkedin", "profile": self.profile})
        self.assertEqual(response.status_code, 502)
        self.assertIn("configured SerpApi key", response.json()["detail"])

    def test_last_24_hours_uses_a_rolling_cutoff_and_filters_before_limiting(self):
        now = datetime(2026, 11, 29, 10, tzinfo=UTC)
        alternatives = {
            "stale": (now - timedelta(hours=24, seconds=1)).isoformat(),
            "date-only": now.date().isoformat(),
            "future": (now + timedelta(seconds=1)).isoformat(),
            "boundary": (now - timedelta(hours=24)).isoformat(),
            "yesterday": (now - timedelta(hours=12)).isoformat(),
        }
        feed = [
            {"id": key, "title": key, "publishedAt": published_at, "isListed": True,
             "jobUrl": f"https://jobs.ashbyhq.com/fixture/{key}"}
            for key, published_at in alternatives.items()
        ]
        with patch.object(settings, "company_job_boards", "fixture:Fixture Labs"), patch.object(
            CompanyConnector, "_fetch_board", return_value=feed,
        ), patch("app.services.ingestion.pipeline.datetime", wraps=datetime) as clock:
            clock.now.return_value = now
            response = self.client.post("/jobs/discover", json={
                "profile": self.profile, "posted_within_days": 1, "limit": 2,
            })
            search = self.client.get("/jobs", params={"posted_within_days": 1, "limit": 2})

        for result in (response, search):
            self.assertEqual(result.status_code, 200, result.text)
            self.assertCountEqual([job["title"] for job in result.json()["jobs"]], ["boundary", "yesterday"])

    def test_last_24_hours_respects_cached_search_age(self):
        now = datetime(2026, 11, 29, 10, tzinfo=UTC)
        response = Mock()
        response.json.return_value = {
            "search_metadata": {"created_at": "2026-11-29 08:00:00 UTC"},
            "jobs_results": [
                {"job_id": key, "title": key, "company_name": "Fixture Labs",
                 "source_link": f"https://www.linkedin.com/jobs/view/{key}",
                 "detected_extensions": {"posted_at": age}}
                for key, age in {"expired": "23 hours ago", "date-only": "Today", "current": "12 hours ago"}.items()
            ],
        }
        with patch.object(settings, "serpapi_api_key", "fixture"), patch(
            "app.connectors.search_board.requests.get", return_value=response,
        ):
            jobs = SearchBoardConnector("linkedin").fetch(
                "analyst", posted_since=now - timedelta(hours=24), posted_until=now,
            )
        self.assertEqual([job.source_job_id for job in jobs], ["current"])
        self.assertEqual(jobs[0].posted_timestamp, datetime(2026, 11, 28, 20, tzinfo=UTC))

    def test_board_fetches_next_page_when_initial_results_are_stale_or_from_other_domains(self):
        def listing(key, url, age):
            return {
                "job_id": key,
                "title": "Data Analyst",
                "company_name": "Fixture Labs",
                "apply_options": [{"link": url}],
                "detected_extensions": {"posted_at": age},
            }

        first = Mock()
        first.json.return_value = {"jobs_results": [
            listing("stale", "https://ph.jobstreet.com/job/old", "8 days ago"),
            listing("other", "https://jobstreet.com.example/job", "1 day ago"),
        ], "serpapi_pagination": {"next_page_token": "page-two"}}
        second = Mock()
        second.json.return_value = {"jobs_results": [
            listing("current", "https://ph.jobstreet.com/job/current", "2 days ago"),
        ]}
        with patch.object(settings, "serpapi_api_key", "fixture"), patch(
            "app.connectors.search_board.requests.get", side_effect=[first, second],
        ) as fetch:
            jobs = SearchBoardConnector("jobstreet").fetch(
                "data analyst", limit=1, posted_since=self.today - timedelta(days=7),
            )

        self.assertEqual([job.source_job_id for job in jobs], ["current"])
        self.assertEqual(jobs[0].posted_at, self.today - timedelta(days=2))
        self.assertEqual(fetch.call_args.kwargs["params"]["next_page_token"], "page-two")

    def test_source_menu_has_requested_boards_and_rejects_remoteok(self):
        sources = self.client.get("/sources").json()
        self.assertEqual(sources["default"], "company")
        self.assertTrue({"linkedin", "jobstreet", "indeed", "company"}.issubset(
            {source["name"] for source in sources["sources"]},
        ))
        self.assertEqual(self.client.get("/jobs", params={"source": "remoteok"}).status_code, 400)
