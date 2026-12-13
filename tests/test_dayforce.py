from datetime import datetime, timezone

import pytest

from scrapers import dayforce

BOARD = "https://jobs.dayforcehcm.com/en-US/corusent/CORUS/profile"

DATA = {
    "jobPostings": [
        {
            "jobPostingId": 20031,
            "jobReqId": 4240,
            "jobTitle": "News Camera/Editor",
            "postingStartTimestampUTC": "2026-11-20T05:00:00+00:00",
            "postingLocations": [
                {"formattedAddress": "Edmonton, AB, Canada"},
                {"formattedAddress": "Remote, Canada"},
            ],
            "jobDescription": (
                "&nbsp;<p>Division: News</p>"
                "<p>Work Status: Part-Time</p>"
                "<p>Use Edius &amp; edit news coverage.</p>"
            ),
        },
        {
            "jobPostingId": 20032,
            "jobTitle": "Analyst",
            "postingLocations": [],
            "jobDescription": "",
        },
        {"jobTitle": "Posting without an ID"},
    ]
}


def test_parse_board_url_accepts_profile_links_and_returns_public_search_endpoint():
    board = dayforce.parse_board_url(BOARD)
    assert board["locale"] == "en-US"
    assert board["client_namespace"] == "corusent"
    assert board["board_code"] == "CORUS"
    assert board["board_url"] == "https://jobs.dayforcehcm.com/en-US/corusent/CORUS"
    assert board["search_url"] == (
        "https://jobs.dayforcehcm.com/api/geo/corusent/jobposting/search"
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/en-US/corusent/CORUS",
        "https://jobs.dayforcehcm.com/en-US/corusent",
        "https://jobs.dayforcehcm.com/corusent/CORUS",
    ],
)
def test_parse_board_url_rejects_unrecognized_urls(url):
    with pytest.raises(ValueError, match="Expected a Dayforce board URL"):
        dayforce.parse_board_url(url)


def test_parse_jobs_extracts_description_location_and_posted_date():
    first, second = dayforce.parse_jobs(DATA, BOARD)

    assert first.source_job_id == "20031"
    assert first.url == "https://jobs.dayforcehcm.com/en-US/corusent/CORUS/jobs/20031"
    assert first.title == "News Camera/Editor"
    assert first.location == "Edmonton, AB, Canada; Remote, Canada"
    assert first.posted_at == datetime(2026, 11, 20, 5, tzinfo=timezone.utc)
    assert first.description == "Division: News\nWork Status: Part-Time\nUse Edius & edit news coverage."
    assert second.location == ""
    assert second.posted_at is None


def test_parse_jobs_rejects_unexpected_response_shape():
    with pytest.raises(ValueError, match="missing its jobPostings list"):
        dayforce.parse_jobs({"jobs": []}, BOARD)


def test_parse_jobs_accepts_a_valid_empty_board():
    assert dayforce.parse_jobs({"jobPostings": []}, BOARD) == []
