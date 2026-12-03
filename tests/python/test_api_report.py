import csv
from typing import ClassVar

import pandas as pd
import pytest

from python.reporting.api_report import (
    export_records,
    extract_records,
    fetch_records,
    main,
    same_origin,
)


class FakeResponse:
    def __init__(self, payload, headers=None):
        self.payload = payload
        self.headers = headers or {}

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    responses: ClassVar[dict] = {}
    headers: ClassVar[dict | None] = None

    def __init__(self):
        self.headers = {}

    def __enter__(self):
        FakeSession.headers = self.headers
        return self

    def __exit__(self, *_args):
        return False

    def get(self, url, timeout):
        return FakeSession.responses[url]


def test_extract_records_selects_nested_data_and_next_link():
    records, next_link = extract_records(
        {"data": {"items": [{"id": 1}]}, "links": {"next": "/page/2"}},
        "data.items",
    )
    assert records == [{"id": 1}]
    assert next_link == "/page/2"


def test_fetch_records_follows_same_origin_pages_and_uses_bearer_auth(monkeypatch):
    FakeSession.responses = {
        "https://api.example.test/items": FakeResponse(
            {"results": [{"id": 1}], "next": "/items?page=2"}
        ),
        "https://api.example.test/items?page=2": FakeResponse({"results": [{"id": 2}]}),
    }
    monkeypatch.setattr("python.reporting.api_report.requests.Session", FakeSession)

    records = fetch_records("https://api.example.test/items", token="secret")

    assert records == [{"id": 1}, {"id": 2}]
    assert FakeSession.headers == {"Authorization": "Bearer secret"}


def test_fetch_records_rejects_external_next_links_before_request(monkeypatch):
    FakeSession.responses = {
        "https://api.example.test/items": FakeResponse(
            {"items": [{"id": 1}], "next": "https://other.example.test/data"}
        )
    }
    monkeypatch.setattr("python.reporting.api_report.requests.Session", FakeSession)

    with pytest.raises(ValueError, match="API's origin"):
        fetch_records("https://api.example.test/items", token="secret")


def test_fetch_records_stops_repeated_pagination_urls(monkeypatch):
    FakeSession.responses = {
        "https://api.example.test/items": FakeResponse(
            {"items": [{"id": 1}], "next": "/items"}
        )
    }
    monkeypatch.setattr("python.reporting.api_report.requests.Session", FakeSession)

    with pytest.raises(ValueError, match="loop detected"):
        fetch_records("https://api.example.test/items")


def test_fetch_records_enforces_page_limit(monkeypatch):
    FakeSession.responses = {
        "https://api.example.test/items": FakeResponse(
            {"items": [{"id": 1}], "next": "/items?page=2"}
        ),
        "https://api.example.test/items?page=2": FakeResponse(
            {"items": [{"id": 2}], "next": "/items?page=3"}
        ),
    }
    monkeypatch.setattr("python.reporting.api_report.requests.Session", FakeSession)

    with pytest.raises(ValueError, match="page limit"):
        fetch_records("https://api.example.test/items", max_pages=2)


def test_same_origin_compares_effective_default_ports():
    assert same_origin("https://api.example.test", "https://api.example.test:443/x")
    assert not same_origin("https://api.example.test", "http://api.example.test/x")


def test_export_records_flattens_nested_objects_to_csv(tmp_path):
    output = tmp_path / "report.csv"
    export_records([{"id": 1, "owner": {"name": "Ada"}}], output, "csv")

    with output.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows == [{"id": "1", "owner.name": "Ada"}]


def test_export_records_writes_excel(tmp_path):
    output = tmp_path / "report.xlsx"
    export_records([{"id": 1}], output, "excel")

    assert pd.read_excel(output).to_dict("records") == [{"id": 1}]


def test_cli_uses_environment_token_and_writes_csv(monkeypatch, tmp_path, capsys):
    FakeSession.responses = {
        "https://api.example.test/items": FakeResponse({"items": [{"id": 1}]})
    }
    monkeypatch.setattr("python.reporting.api_report.requests.Session", FakeSession)
    monkeypatch.setenv("REPORT_TOKEN", "token-value")

    result = main(
        [
            "https://api.example.test/items",
            "--token-env",
            "REPORT_TOKEN",
            "--output",
            str(tmp_path / "report.csv"),
        ]
    )

    assert result == 0
    assert "Exported 1 record(s)" in capsys.readouterr().out
    assert FakeSession.headers == {"Authorization": "Bearer token-value"}


def test_cli_rejects_unknown_output_extension(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["https://api.example.test/items", "-o", str(tmp_path / "report.txt")])
    assert exc.value.code == 2
