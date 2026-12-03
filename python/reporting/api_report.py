#!/usr/bin/env python3
"""Fetch paginated REST API records and export them as CSV or Excel."""

import argparse
import os
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests

DEFAULT_TIMEOUT = 15.0
DEFAULT_MAX_PAGES = 100
MAX_ALLOWED_PAGES = 1000


def get_nested_value(payload, key):
    value = payload
    for part in key.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def extract_records(payload, records_key):
    """Return records and an optional next-page link from a JSON response."""
    next_url = None
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        records = get_nested_value(payload, records_key) if records_key else None
        if records_key is None:
            for key in ("data", "results", "items", "records"):
                candidate = payload.get(key)
                if isinstance(candidate, list):
                    records = candidate
                    break
        next_url = payload.get("next")
        if next_url is None and isinstance(payload.get("links"), dict):
            next_url = payload["links"].get("next")
    else:
        raise TypeError("the API response must be a JSON object or array")

    if not isinstance(records, list):
        raise TypeError(
            "could not find a record array; use --records-key to select one"
        )
    if any(not isinstance(record, dict) for record in records):
        raise ValueError("each API record must be a JSON object")
    if next_url is not None and not isinstance(next_url, str):
        raise ValueError("the API next-page link must be a string")
    return records, next_url


def link_header_next(response):
    """Return the next link from an RFC 8288 Link header, if present."""
    for link in requests.utils.parse_header_links(response.headers.get("Link", "")):
        if "next" in link.get("rel", "").split():
            return link.get("url")
    return None


def same_origin(first, second):
    left = urlparse(first)
    right = urlparse(second)
    left_port = left.port or (443 if left.scheme == "https" else 80)
    right_port = right.port or (443 if right.scheme == "https" else 80)
    return (
        right.scheme in {"http", "https"}
        and left.scheme == right.scheme
        and left.hostname == right.hostname
        and left_port == right_port
        and right.username is None
        and right.password is None
    )


def fetch_records(
    endpoint,
    *,
    token=None,
    records_key=None,
    timeout=DEFAULT_TIMEOUT,
    max_pages=DEFAULT_MAX_PAGES,
):
    """Fetch records from same-origin next links, stopping at a bounded page count."""
    if not endpoint.startswith(("http://", "https://")):
        raise ValueError("endpoint must be an absolute http(s) URL")
    if max_pages < 1 or max_pages > MAX_ALLOWED_PAGES:
        raise ValueError(f"max_pages must be between 1 and {MAX_ALLOWED_PAGES}")
    if timeout <= 0:
        raise ValueError("timeout must be greater than zero")

    headers = {"Authorization": f"Bearer {token}"} if token else {}
    records = []
    seen_urls = set()
    current_url = endpoint

    with requests.Session() as session:
        session.headers.update(headers)
        for page_number in range(1, max_pages + 1):
            current_url = urljoin(endpoint, current_url)
            if not same_origin(endpoint, current_url):
                raise ValueError("pagination links must remain on the API's origin")
            if current_url in seen_urls:
                raise ValueError(f"pagination loop detected at {current_url}")
            seen_urls.add(current_url)

            response = session.get(current_url, timeout=timeout)
            response.raise_for_status()
            page_records, next_url = extract_records(response.json(), records_key)
            records.extend(page_records)
            if not next_url:
                next_url = link_header_next(response)
            if not next_url:
                return records
            current_url = urljoin(current_url, next_url)
            if page_number == max_pages:
                raise ValueError(f"API exceeded the page limit ({max_pages})")

    return records


def export_records(records, output, file_format):
    frame = pd.json_normalize(records, sep=".")
    if file_format == "csv":
        frame.to_csv(output, index=False)
    else:
        frame.to_excel(output, index=False)


def build_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Fetch JSON records from a REST API, follow same-origin pagination "
            "links, and export a flattened CSV or Excel report."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  python3 python/reporting/api_report.py https://api.example.com/v1/issues -o issues.csv
  API_TOKEN=... python3 python/reporting/api_report.py https://api.example.com/v1/issues -o issues.xlsx
  python3 python/reporting/api_report.py https://api.example.com/v1/items -o items.csv --records-key data.items
""",
    )
    parser.add_argument("endpoint", help="absolute http(s) API endpoint")
    parser.add_argument(
        "-o", "--output", required=True, type=Path, help="output CSV or XLSX file"
    )
    parser.add_argument(
        "--format",
        choices=("csv", "excel"),
        help="output format (default: inferred from the output extension)",
    )
    parser.add_argument(
        "--token-env",
        default="API_TOKEN",
        help="environment variable containing a bearer token (default: API_TOKEN)",
    )
    parser.add_argument(
        "--no-auth",
        action="store_true",
        help="do not use a bearer token, even if API_TOKEN is set",
    )
    parser.add_argument(
        "--records-key",
        help="dot-separated JSON key for the record array (for example data.items)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"request timeout in seconds (default: {DEFAULT_TIMEOUT:g})",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=DEFAULT_MAX_PAGES,
        help=f"maximum pagination pages (1-{MAX_ALLOWED_PAGES}; default: {DEFAULT_MAX_PAGES})",
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    file_format = args.format
    if file_format is None:
        suffix = args.output.suffix.lower()
        if suffix == ".csv":
            file_format = "csv"
        elif suffix == ".xlsx":
            file_format = "excel"
        else:
            parser.error("output extension must be .csv or .xlsx, or specify --format")
    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")
    if not 1 <= args.max_pages <= MAX_ALLOWED_PAGES:
        parser.error(f"--max-pages must be between 1 and {MAX_ALLOWED_PAGES}")

    token = None if args.no_auth else os.environ.get(args.token_env)
    if not args.no_auth and args.token_env in os.environ and not token:
        print(f"error: {args.token_env} is set but empty", file=sys.stderr)
        return 1

    try:
        records = fetch_records(
            args.endpoint,
            token=token,
            records_key=args.records_key,
            timeout=args.timeout,
            max_pages=args.max_pages,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        export_records(records, args.output, file_format)
    except (requests.RequestException, TypeError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"Exported {len(records)} record(s) to {args.output} ({file_format}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
