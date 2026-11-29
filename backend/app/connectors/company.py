"""Public employer listings from Ashby-hosted career boards."""

import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from urllib.parse import urlsplit

from app.connectors.base_connector import BaseConnector, in_posting_window, posting_timestamp
from app.core.config import settings
from app.schemas.jobs import RawJobPosting

logger = logging.getLogger(__name__)


def public_url(value: str) -> str | None:
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    return value if url.scheme in ("http", "https") and url.hostname else None


def posting_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat((value or "")[:10])
    except ValueError:
        return None


class CompanyConnector(BaseConnector):
    source_name = "company"
    default_timeout = 8
    max_retries = 0

    def _fetch_board(self, board: tuple[str, str]) -> list[dict] | None:
        slug, _ = board
        try:
            data = self._get_with_retry(f"https://api.ashbyhq.com/posting-api/job-board/{slug}").json()
            jobs = data["jobs"]
            if isinstance(jobs, list):
                return jobs
        except (RuntimeError, ValueError, KeyError, TypeError):
            logger.warning("Company job board unavailable: %s", slug)
        return None

    def fetch(self, query: str, limit: int = 20, **filters) -> list[RawJobPosting]:
        boards = []
        for entry in settings.company_job_boards.split(","):
            slug, _, company = entry.strip().partition(":")
            slug = slug.strip()
            if re.fullmatch(r"[\w-]+", slug, re.ASCII):
                boards.append((slug, company.strip() or slug))
        if not boards:
            raise RuntimeError("No company career boards are configured.")

        with ThreadPoolExecutor(max_workers=4) as executor:
            feeds = list(executor.map(self._fetch_board, boards))
        if all(feed is None for feed in feeds):
            raise RuntimeError("Company career boards are temporarily unavailable.")

        words = query.casefold().split()
        cutoff = filters.get("posted_since")
        as_of = filters.get("posted_until") or datetime.now().astimezone()
        employment_types = {"full-time": "FullTime", "part-time": "PartTime", "contract": "Contract", "freelance": "Contract"}
        employment_type = employment_types.get(filters.get("employment_type", ""))
        results = []
        for (slug, company), feed in zip(boards, feeds):
            for posting in feed or []:
                if not isinstance(posting, dict) or posting.get("isListed") is not True:
                    continue
                posted_at = posting_date(posting.get("publishedAt"))
                timestamp = posting_timestamp(posting.get("publishedAt"))
                if not in_posting_window(posted_at, timestamp, cutoff, as_of):
                    continue
                if filters.get("remote_only") and posting.get("workplaceType") != "Remote":
                    continue
                if employment_type and posting.get("employmentType") != employment_type:
                    continue
                job_id = posting.get("id")
                title = (posting.get("title") or "").strip()
                url = public_url(posting.get("jobUrl") or "")
                description = posting.get("descriptionPlain") or ""
                searchable = f"{title} {company} {description}".casefold()
                if not (job_id and title and url and all(word in searchable for word in words)):
                    continue
                results.append(RawJobPosting(
                    source=self.source_name,
                    source_job_id=f"{slug}:{job_id}",
                    url=url,
                    title=title,
                    company=company,
                    location=posting.get("location") or None,
                    posted_at=posted_at,
                    posted_timestamp=timestamp,
                    description=description,
                ))

        return sorted(results, key=lambda job: job.posted_at or date.min, reverse=True)[:limit]
