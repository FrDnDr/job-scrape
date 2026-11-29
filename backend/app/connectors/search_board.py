"""Board listings from the optional SerpApi Google Jobs search."""

import re
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

import requests

from app.connectors.base_connector import BaseConnector, in_posting_window, posting_timestamp
from app.connectors.company import posting_date, public_url
from app.core.config import settings
from app.schemas.jobs import RawJobPosting

BOARDS = {
    "linkedin": ("LinkedIn", "linkedin.com"),
    "jobstreet": ("JobStreet", "jobstreet.com"),
    "indeed": ("Indeed", "indeed.com"),
}


def provider_posted_date(value: str, today: date) -> date | None:
    if value.casefold() in ("today", "just posted"):
        return today
    match = re.fullmatch(r"(\d{1,3}) (minute|hour|day|week)s? ago", value.casefold().strip())
    if match:
        amount, unit = match.groups()
        days = int(amount) * {"minute": 0, "hour": 0, "day": 1, "week": 7}[unit]
        return today - timedelta(days=days)
    return posting_date(value)


def provider_posted_timestamp(value: str, observed_at: datetime | None) -> datetime | None:
    absolute = posting_timestamp(value)
    if absolute is not None or observed_at is None:
        return absolute
    age = value.casefold().strip()
    if age == "just posted":
        return observed_at
    match = re.fullmatch(r"(\d{1,3}) (minute|hour)s? ago", age)
    if not match:
        return None
    amount, unit = match.groups()
    return observed_at - timedelta(minutes=int(amount) * (60 if unit == "hour" else 1))


class SearchBoardConnector(BaseConnector):
    def __init__(self, source: str) -> None:
        self.source_name = source

    def fetch(self, query: str, limit: int = 20, **filters) -> list[RawJobPosting]:
        label, domain = BOARDS[self.source_name]
        if not settings.serpapi_api_key:
            raise RuntimeError(f"{label} listings require a configured SerpApi key.")

        results = []
        seen: set[str] = set()
        cutoff = filters.get("posted_since")
        as_of = filters.get("posted_until") or datetime.now().astimezone()
        params = {
            "engine": "google_jobs", "q": f"{query or 'jobs'} {label}",
            "gl": "ph", "hl": "en", "location": "Philippines", "api_key": settings.serpapi_api_key,
        }
        for _ in range(2):
            try:
                response = requests.get("https://serpapi.com/search.json", params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                if data.get("error") and data.get("search_metadata", {}).get("status") != "Success":
                    raise ValueError
            except (requests.RequestException, ValueError, AttributeError):
                if results:
                    break
                raise RuntimeError(f"{label} search is temporarily unavailable.") from None

            metadata = data.get("search_metadata") or {}
            observed_at = posting_timestamp(metadata.get("created_at"))
            if observed_at is not None:
                observed_at = min(observed_at, as_of)
            for item in data.get("jobs_results") or []:
                if not isinstance(item, dict):
                    continue
                urls = [item.get("source_link")] + [
                    option.get("link") for option in item.get("apply_options") or []
                    if isinstance(option, dict)
                ]
                url = next((
                    value for value in urls if value and public_url(value)
                    and ((host := urlsplit(value).hostname) == domain or host.endswith("." + domain))
                ), None)
                job_id = item.get("job_id") or url
                title = item.get("title") or item.get("job_title")
                company = item.get("company_name")
                if not (url and job_id and title and company) or job_id in seen:
                    continue
                details = item.get("detected_extensions") or {}
                age = details.get("posted_at") or ""
                timestamp = provider_posted_timestamp(age, observed_at)
                posted_at = timestamp.astimezone(as_of.tzinfo).date() if timestamp else provider_posted_date(age, as_of.date())
                if not in_posting_window(posted_at, timestamp, cutoff, as_of):
                    continue
                if filters.get("remote_only") and not details.get("work_from_home"):
                    continue
                seen.add(job_id)
                results.append(RawJobPosting(
                    source=self.source_name, source_job_id=job_id, url=url,
                    title=title, company=company, posted_at=posted_at, posted_timestamp=timestamp,
                    location=item.get("location"), description=item.get("description") or "",
                ))
            token = data.get("serpapi_pagination", {}).get("next_page_token")
            if not token or len(results) >= limit:
                break
            params["next_page_token"] = token
        return results
