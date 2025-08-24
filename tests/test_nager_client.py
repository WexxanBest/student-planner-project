import responses

from planner_cli.models import NAGER_BASE_URL
from planner_cli.nager_client import NagerClientError, fetch_public_holidays


@responses.activate
def test_fetch_success_parses_array():
    year, country = 2025, "RU"
    url = f"{NAGER_BASE_URL}/{year}/{country}"
    payload = [{"date": "2025-01-01", "localName": "Test", "name": "Test"}]
    responses.add(responses.GET, url, json=payload, status=200)

    data = fetch_public_holidays(year, country)
    assert isinstance(data, list)
    assert data[0]["date"] == "2025-01-01"


@responses.activate
def test_fetch_http_error_raises_code1():
    year, country = 2025, "RU"
    url = f"{NAGER_BASE_URL}/{year}/{country}"
    responses.add(responses.GET, url, status=500)

    try:
        fetch_public_holidays(year, country)
        assert False, "should raise"
    except NagerClientError as e:
        assert e.code == 1
        assert "responded with 500" in e.message


@responses.activate
def test_fetch_invalid_json_raises_code2():
    year, country = 2025, "RU"
    url = f"{NAGER_BASE_URL}/{year}/{country}"
    responses.add(
        responses.GET, url, body="not-json", content_type="application/json", status=200
    )

    try:
        fetch_public_holidays(year, country)
        assert False, "should raise"
    except NagerClientError as e:
        assert e.code == 2


@responses.activate
def test_fetch_empty_array_is_error_code2():
    year, country = 2025, "RU"
    url = f"{NAGER_BASE_URL}/{year}/{country}"
    responses.add(responses.GET, url, json=[], status=200)

    try:
        fetch_public_holidays(year, country)
        assert False, "should raise"
    except NagerClientError as e:
        assert e.code == 2
        assert "Empty holidays list" in e.message
