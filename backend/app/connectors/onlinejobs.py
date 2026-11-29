"""
onlinejobs.py — OnlineJobs.ph connector.

OnlineJobs.ph is the primary Philippine remote job board (spec: initial target).

Strategy:
    Scrape the public job listing pages using requests + BeautifulSoup.
    The site uses a standard HTML listing format accessible without login.

Endpoint:
    https://www.onlinejobs.ph/jobseekers/jobsearch?jobkeyword=<query>

Pagination:
    Requests /jobseekers/jobsearch/{page} for page 2+. We stop when a page
    returns no jobs or the limit is reached.

Rate limiting:
    1.5 seconds between page requests to avoid triggering bot detection.

Error handling:
    On HTTP error or parsing failure, logs the error and returns whatever
    jobs were collected so far (graceful partial results).
"""

from __future__ import annotations

import logging
import re
from datetime import date, datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

from app.connectors.base_connector import BaseConnector, in_posting_window, posting_timestamp
from app.preprocessing.job_cleaner import clean_description
from app.schemas.jobs import RawJobPosting

logger = logging.getLogger(__name__)
JOB_PATH = re.compile(r"^/jobseekers/job/(?:[^/]+-)?(\d+)/?$")

try:
    from bs4 import BeautifulSoup
    _BS4_AVAILABLE = True
except ImportError:
    _BS4_AVAILABLE = False


class OnlineJobsConnector(BaseConnector):
    source_name = "onlinejobs"
    base_url = "https://www.onlinejobs.ph/jobseekers/jobsearch"
    rate_limit_seconds = 1.5
    max_pages = 5  # cap pages per request to be polite

    _HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    def fetch(self, query: str, limit: int = 20, **filters: Any) -> list[RawJobPosting]:
        """
        Scrape OnlineJobs.ph for job postings matching the query.

        Supported filters:
            remote_only (bool)         — filter to remote-tagged jobs
            experience_level (str)     — "junior" | "mid" | "senior"
            employment_type (str)      — "full-time" | "part-time" | "contract"
        """
        if not _BS4_AVAILABLE:
            raise RuntimeError(
                "beautifulsoup4 is required for OnlineJobs.ph scraping. "
                "Run: pip install beautifulsoup4"
            )

        jobs: list[RawJobPosting] = []
        seen_ids: set[str] = set()
        page = 1
        remote_only = filters.get("remote_only", False)
        experience_level = str(filters.get("experience_level", "")).lower()
        employment_type = str(filters.get("employment_type", "")).lower()
        cutoff = filters.get("posted_since")
        as_of = filters.get("posted_until") or datetime.now().astimezone()
        params = self._build_search_params(query, employment_type)

        while len(jobs) < limit and page <= self.max_pages:
            url = self.base_url if page == 1 else f"{self.base_url}/{page}"

            try:
                response = self._get_with_retry(
                    url,
                    headers=self._HEADERS,
                    params=params,
                )
            except Exception as exc:
                logger.warning(
                    "[onlinejobs] Failed fetching page %d for '%s': %s", page, query, exc
                )
                if page == 1:
                    raise RuntimeError("OnlineJobs.ph is temporarily unavailable.") from exc
                break

            page_jobs = self._parse_page(response.text, query)
            if not page_jobs:
                logger.info("[onlinejobs] No more jobs found on page %d", page)
                break

            # Apply filters
            for job in page_jobs:
                if len(jobs) >= limit:
                    break
                if job.source_job_id in seen_ids:
                    continue
                if not in_posting_window(job.posted_at, job.posted_timestamp, cutoff, as_of):
                    continue

                desc_lower = job.description.lower()
                title_lower = job.title.lower()

                if remote_only and "remote" not in desc_lower and "remote" not in (job.location or "").lower():
                    continue

                if experience_level:
                    if experience_level == "junior" and any(
                        w in title_lower for w in ("senior", "lead", "principal")
                    ):
                        continue
                    elif experience_level == "senior" and any(
                        w in title_lower for w in ("junior", "jr", "entry")
                    ):
                        continue

                jobs.append(job)
                seen_ids.add(job.source_job_id)

            page += 1
            if page <= self.max_pages and len(jobs) < limit:
                self._rate_limit()

        logger.info("[onlinejobs] Collected %d jobs for query '%s'", len(jobs), query)
        return jobs

    def _build_search_params(self, query: str, employment_type: str = "") -> dict[str, Any]:
        """Build OnlineJobs.ph search params for keyword and employment filters."""
        params: dict[str, Any] = {
            "jobkeyword": query,
            "skill_tags": "",
            "isFromJobsearchForm": "1",
        }

        employment_params = {
            "full-time": ("fullTime",),
            "part-time": ("partTime",),
            "contract": ("gig",),
            "freelance": ("gig",),
        }.get(employment_type, ("gig", "partTime", "fullTime"))

        for param in employment_params:
            params[param] = "on"

        return params

    def _parse_page(self, html: str, query: str) -> list[RawJobPosting]:
        """Parse a single results page and return RawJobPosting records."""
        soup = BeautifulSoup(html, "html.parser")
        jobs: list[RawJobPosting] = []

        wrapped_cards = soup.select(".results > a[href*='/jobseekers/job/']")
        if wrapped_cards:
            cards = [(link.select_one(".latest-job-post") or link, link) for link in wrapped_cards]
        else:
            legacy_cards = soup.select("div[class*='job-post'], article[class*='job'], div.job-item")
            cards = [(card, card.select_one("a[href*='/jobseekers/job/']")) for card in legacy_cards]
            if not cards:
                cards = [(link, link) for link in soup.select("a[href*='/jobseekers/job/']")]

        seen: set[str] = set()
        for card, link in cards:
            try:
                if not link:
                    continue

                title = (card.select_one("h2, h3, h4, h5, h6, .job-title") or link).get_text(" ", strip=True)
                full_url = urljoin(self.base_url, link["href"])
                url = urlsplit(full_url)
                match = JOB_PATH.fullmatch(url.path)
                if not title or not match or url.hostname not in ("onlinejobs.ph", "www.onlinejobs.ph"):
                    continue
                job_id = match.group(1)
                if job_id in seen:
                    continue

                # Company
                company_el = (
                    card.select_one("[class*='company']")
                    or card.select_one("[class*='employer']")
                    or card.select_one("span.employer")
                )
                company = company_el.get_text(strip=True) if company_el else "Unknown employer"

                # Description
                desc_el = (
                    card.select_one("[class*='desc']")
                    or card.select_one("p")
                )
                desc_text = desc_el.get_text(separator=" ", strip=True) if desc_el else title

                meta_texts = [
                    el.get_text(" ", strip=True)
                    for el in card.select("[class*='job-meta'], [class*='job-type'], [class*='type']")
                    if el.get_text(" ", strip=True)
                ]
                description = clean_description(" ".join([desc_text, *meta_texts]))

                # Salary
                salary_el = card.select_one("[class*='salary'], [class*='pay'], .rate")
                salary = salary_el.get_text(strip=True) if salary_el else None

                # Location / tags
                location_el = card.select_one("[class*='location']") or card.select_one("[class*='place']")
                location = location_el.get_text(strip=True) if location_el else None

                # Skills from tag pills
                skill_els = card.select("[class*='skill']") or card.select("[class*='tag']")
                skills = [el.get_text(strip=True) for el in skill_els if el.get_text(strip=True)]
                if skills:
                    skills = list(dict.fromkeys(skills))

                posted_at, timestamp = self._extract_posted_at(card.get_text(" ", strip=True))

                jobs.append(
                    RawJobPosting(
                        source=self.source_name,
                        source_job_id=job_id,
                        url=full_url,
                        title=title,
                        company=company,
                        skills=skills,
                        salary=salary,
                        location=location,
                        posted_at=posted_at,
                        posted_timestamp=timestamp,
                        description=description or title,
                    )
                )
                seen.add(job_id)
            except Exception as exc:
                logger.debug("[onlinejobs] Skipping malformed card: %s", exc)
                continue

        return jobs

    def _extract_posted_at(self, text: str) -> tuple[date | None, datetime | None]:
        """Read the posting date and interpret unzoned listing times as Philippine time."""
        iso_date = re.search(
            r"\bPosted on\s+(\d{4}-\d{2}-\d{2})\b(?:[ T](\d{2}:\d{2}:\d{2})(Z|[+-]\d{2}:\d{2})?)?",
            text,
            re.I,
        )
        if iso_date:
            day, clock, zone = iso_date.groups()
            try:
                posted_at = date.fromisoformat(day)
            except ValueError:
                return None, None
            timestamp = posting_timestamp(f"{day}T{clock}{zone or '+08:00'}") if clock else None
            return posted_at, timestamp
        match = re.search(
            r"\bPosted\s+(?:on\s+)?([A-Z][a-z]{2,8}\s+\d{1,2},\s+\d{4})",
            text,
            re.I,
        )
        if not match:
            return None, None

        for fmt in ("%b %d, %Y", "%B %d, %Y"):
            try:
                return datetime.strptime(match.group(1), fmt).date(), None
            except ValueError:
                continue
        return None, None
