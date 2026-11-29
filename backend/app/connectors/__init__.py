"""
connectors package — Source-specific job data connectors.

Each connector is responsible for:
- Fetching job postings from one external platform
- Pagination, retry handling, and rate limiting
- Parsing platform-specific HTML / JSON into RawJobPosting records

Connectors cover public company job boards, search provider listings, and OnlineJobs.ph.
"""
