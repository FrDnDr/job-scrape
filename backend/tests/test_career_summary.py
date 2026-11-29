import json
import unittest
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import router
from app.core.config import settings


class CareerSummaryTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        job = {
            "source": "remoteok",
            "company": "Fixture Labs",
            "skills": ["Python", "SQL"],
            "description": "Requires 2 years of experience and a bachelor's degree.",
        }
        self.payload = {
            "profile": {
                "candidate_name": "Fixture Candidate",
                "resume_text": "Private fixture text",
                "skills": ["Python"],
                "technologies": ["Python"],
                "years_experience": 3,
                "education_level": "Bachelor's",
            },
            "jobs": [
                {**job, "title": "Data Engineer", "source_job_id": "1"},
                {**job, "title": "Junior Data Engineer", "source_job_id": "2"},
            ],
            "market_snapshot": [{"skill": "SQL", "count": 10}],
        }
        self.report = {
            "titles_to_apply": [{"title": "Data Engineer", "fit": "Good", "reason": "Both roles match Python."}],
            "priorities": [{"rank": 1, "action": "Tailor the résumé for Fixture Labs", "why": "Both roles list Python."}],
            "jobs_to_apply": [{
                "job_title": "Data Engineer",
                "company": "Fixture Labs",
                "match_score": 70,
                "action": "Tailor resume then apply",
                "reason": "Emphasize Python for the Fixture Labs role.",
            }],
            "gaps": [{"skill": "sql", "severity": "Important", "seen_in": "2 of 2 matched jobs"}],
            "improvements": [{"area": "SQL", "action": "Build a small SQL reporting project", "effort": "1 week"}],
            "verdict": "You fit both Fixture Labs roles reasonably well. Python is your strongest match. SQL is the recurring gap. Tailor your résumé for the Data Engineer role first.",
        }

    def post_with_openrouter(self, handler):
        transport = httpx.MockTransport(handler)
        client = httpx.AsyncClient(transport=transport)
        with patch.object(settings, "openrouter_api_key", "test-key"), patch.object(
            settings, "neon_ai_token", None,
        ), patch(
            "app.services.ai.matcher.httpx.AsyncClient", return_value=client,
        ):
            return self.client.post("/match/summary", json=self.payload)

    def test_returns_grounded_report_using_structured_facts(self):
        def complete(request):
            self.assertEqual(str(request.url), "https://openrouter.ai/api/v1/chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer test-key")
            body = json.loads(request.content)
            self.assertEqual(body["model"], settings.openrouter_model)
            self.assertEqual(body["response_format"], {"type": "json_object"})
            self.assertIn("You are a senior career analyst for CareerLens", body["messages"][0]["content"])
            context = json.loads(body["messages"][1]["content"])
            self.assertEqual(set(context["candidate_profile"]), {
                "skills", "technologies", "years_experience", "education_level",
            })
            self.assertEqual(context["market_snapshot"], self.payload["market_snapshot"])
            self.assertEqual([job["match_score"] for job in context["matched_jobs"]], [70, 70])
            self.assertEqual(context["matched_jobs"][0]["missing_skills"], ["sql"])
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(self.report)}}]})

        response = self.post_with_openrouter(complete)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json(), self.report)

    def test_uses_neon_gateway_when_configured(self):
        def complete(request):
            self.assertEqual(str(request.url), "https://gateway.example/v1/chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer neon-test-token")
            self.assertEqual(json.loads(request.content)["model"], "neon-test-model")
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(self.report)}}]})

        client = httpx.AsyncClient(transport=httpx.MockTransport(complete))
        with patch.multiple(
            settings, neon_ai_url="https://gateway.example/", neon_ai_token="neon-test-token",
            neon_ai_model="neon-test-model", openrouter_api_key="openrouter-test-key",
        ), patch("app.services.ai.matcher.httpx.AsyncClient", return_value=client):
            response = self.client.post("/match/summary", json=self.payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), self.report)

    def test_rejects_invented_postings_and_wrong_gap_counts(self):
        for field, value in (("company", "Different Labs"), ("seen_in", "1 of 2 matched jobs")):
            with self.subTest(field=field):
                item = self.report["jobs_to_apply" if field == "company" else "gaps"][0]
                original = item[field]
                item[field] = value
                response = self.post_with_openrouter(lambda _: httpx.Response(
                    200, json={"choices": [{"message": {"content": json.dumps(self.report)}}]},
                ))
                self.assertEqual(response.status_code, 502)
                item[field] = original

    def test_preserves_retry_after_on_rate_limit(self):
        response = self.post_with_openrouter(lambda _: httpx.Response(429, headers={"Retry-After": "20"}))
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["Retry-After"], "20")

    def test_local_match_works_without_openrouter(self):
        with patch.multiple(settings, openrouter_api_key=None, neon_ai_token=None):
            unavailable = self.client.post("/match/summary", json=self.payload)
            match = self.client.post("/match?enrich=false", json={
                "resume_text": "Python developer with 3 years of experience and a bachelor's degree",
                "job": self.payload["jobs"][0],
            })
        self.assertEqual(unavailable.status_code, 503)
        self.assertEqual(match.status_code, 200)
        self.assertEqual(match.json()["missing_skills"], ["sql"])
