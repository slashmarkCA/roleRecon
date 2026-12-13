from datetime import datetime, timezone
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from .base import JobRecord

DAYFORCE_HOST = "jobs.dayforcehcm.com"
UA = "roleRecon/0.1 (personal job-search tool)"
NAVIGATION_TIMEOUT_MS = 45_000
API_TIMEOUT_MS = 45_000


def parse_board_url(board_url):
    """Parse a Dayforce public board URL into its site and search endpoint."""
    parsed = urlparse(board_url)
    segments = [part for part in parsed.path.split("/") if part]
    if (
        parsed.netloc.lower() != DAYFORCE_HOST
        or len(segments) < 3
        or len(segments[0]) != 5
        or segments[0][2] != "-"
    ):
        raise ValueError(
            "Expected a Dayforce board URL like "
            "jobs.dayforcehcm.com/en-US/<client>/<board>"
        )

    locale, client_namespace, board_code = segments[:3]
    board_path = f"/{locale}/{client_namespace}/{board_code}"
    return {
        "host": f"https://{DAYFORCE_HOST}",
        "locale": locale,
        "client_namespace": client_namespace,
        "board_code": board_code,
        "board_url": f"https://{DAYFORCE_HOST}{board_path}",
        "search_url": (
            f"https://{DAYFORCE_HOST}/api/geo/{client_namespace}/jobposting/search"
        ),
    }


def _parse_datetime(value):
    if not value:
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return None
    return result if result.tzinfo else result.replace(tzinfo=timezone.utc)


def _html_to_text(raw):
    return BeautifulSoup(raw or "", "html.parser").get_text("\n", strip=True)


def parse_jobs(data, board_url):
    """Parse the public Dayforce job-search response."""
    board = parse_board_url(board_url)
    if not isinstance(data, dict) or not isinstance(data.get("jobPostings"), list):
        raise ValueError("Dayforce response is missing its jobPostings list")

    records = []
    for posting in data["jobPostings"]:
        posting_id = posting.get("jobPostingId")
        title = (posting.get("jobTitle") or "").strip()
        if posting_id is None or not title:
            continue
        locations = posting.get("postingLocations") or []
        location = "; ".join(
            item["formattedAddress"]
            for item in locations
            if isinstance(item, dict) and item.get("formattedAddress")
        )
        records.append(JobRecord(
            source_job_id=str(posting_id),
            url=f"{board['board_url']}/jobs/{posting_id}",
            title=title,
            location=location,
            posted_at=_parse_datetime(posting.get("postingStartTimestampUTC")),
            description=_html_to_text(posting.get("jobDescription")),
        ))
    return records


def fetch_list(board_url, session=None, options=None):
    board = parse_board_url(board_url)
    search_path = urlparse(board["search_url"]).path

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(user_agent=UA)
            with page.expect_response(
                lambda response: urlparse(response.url).path == search_path,
                timeout=API_TIMEOUT_MS,
            ) as response_info:
                page.goto(
                    board["board_url"],
                    wait_until="domcontentloaded",
                    timeout=NAVIGATION_TIMEOUT_MS,
                )
            response = response_info.value
            if response.status != 200:
                raise ValueError(
                    f"Dayforce public job search returned HTTP {response.status}"
                )
            return parse_jobs(response.json(), board_url)
        finally:
            browser.close()


def fetch_detail(board_url, rec, session=None, options=None):
    return {}
