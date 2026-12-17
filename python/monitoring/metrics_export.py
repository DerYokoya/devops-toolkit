#!/usr/bin/env python3
"""Check URLs and export the results as Prometheus metrics.

Writes a textfile-collector ``.prom`` file and/or pushes to a Prometheus
Pushgateway, so scheduled health checks become scrapeable metrics instead of
log lines nobody reads.
"""

import argparse
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

try:
    from python.monitoring.health_check import check_all, read_urls
except (
    ImportError
):  # run as a loose script: python3 python/monitoring/metrics_export.py
    from health_check import check_all, read_urls

LABEL_NAME = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*")
RESERVED_LABELS = {"job", "url"}


def escape_label(value):
    """Escape a Prometheus label value per the text exposition format."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def format_labels(job, extra):
    pairs = {"job": job, **extra}
    return ",".join(f'{key}="{escape_label(value)}"' for key, value in pairs.items())


def render_metrics(results, job, extra_labels, timestamp):
    """Render check results in Prometheus text exposition format."""
    lines = [
        "# HELP toolkit_url_up 1 if the URL answered below HTTP 400, else 0.",
        "# TYPE toolkit_url_up gauge",
    ]
    lines += [
        "# HELP toolkit_url_http_status_code Last HTTP status code; -1 when no response.",
        "# TYPE toolkit_url_http_status_code gauge",
    ]
    lines += [
        "# HELP toolkit_url_check_duration_seconds How long the check took.",
        "# TYPE toolkit_url_check_duration_seconds gauge",
    ]
    for result in results:
        labels = format_labels(job, {**extra_labels, "url": result.url})
        lines.append(f"toolkit_url_up{{{labels}}} {1 if result.up else 0}")
        status = result.status if result.status is not None else -1
        lines.append(f"toolkit_url_http_status_code{{{labels}}} {status}")
        lines.append(
            f"toolkit_url_check_duration_seconds{{{labels}}} {result.seconds:.6f}"
        )
    lines += [
        "# HELP toolkit_export_last_run_timestamp_seconds Unix time of this export.",
        "# TYPE toolkit_export_last_run_timestamp_seconds gauge",
        (
            f"toolkit_export_last_run_timestamp_seconds{{{format_labels(job, extra_labels)}}} "
            f"{timestamp:.3f}"
        ),
    ]
    return "\n".join(lines) + "\n"


def push_metrics(base_url, job, body, timeout):
    """POST metrics to a Pushgateway. Replaces prior metrics for this job."""
    url = f"{base_url.rstrip('/')}/metrics/job/{quote(job, safe='')}"
    response = requests.post(url, data=body.encode(), timeout=timeout)
    response.raise_for_status()


def parse_labels(pairs):
    """Turn ['k=v', ...] into a dict, rejecting bad or reserved names."""
    labels = {}
    for pair in pairs or []:
        key, sep, value = pair.partition("=")
        if not sep or not LABEL_NAME.fullmatch(key):
            raise ValueError(f"--label must be NAME=value, got: {pair!r}")
        if key in RESERVED_LABELS:
            raise ValueError(f"--label {key} is reserved")
        labels[key] = value
    return labels


def build_parser():
    parser = argparse.ArgumentParser(
        description=(
            "Check http(s) URLs and write the results as Prometheus metrics, "
            "either to a textfile-collector .prom file or a Pushgateway. "
            "Exits with status 1 if any URL is down."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  # Write a .prom file for node_exporter's textfile collector
  python3 python/monitoring/metrics_export.py --file urls.txt -o /var/lib/node_exporter/textfile_collector/toolkit.prom

  # Push results to a Pushgateway instead
  python3 python/monitoring/metrics_export.py https://example.com --push http://localhost:9091 --job edge

  # Tag every metric with an environment label
  python3 python/monitoring/metrics_export.py https://example.com -o out.prom --label env=prod
""",
    )
    parser.add_argument("urls", nargs="*", help="http(s) URLs to check")
    parser.add_argument(
        "-f", "--file", type=Path, help="text file with one URL per line"
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="write metrics to this .prom file (textfile collector)",
    )
    parser.add_argument(
        "--push",
        metavar="URL",
        help="push metrics to a Prometheus Pushgateway base URL",
    )
    parser.add_argument(
        "--job",
        default="devops-toolkit",
        help="job label for every metric and the Pushgateway grouping key "
        "(default: devops-toolkit)",
    )
    parser.add_argument(
        "--label",
        action="append",
        metavar="NAME=VALUE",
        help="extra label on every metric; repeatable",
    )
    parser.add_argument(
        "-t",
        "--timeout",
        type=float,
        default=5.0,
        help="seconds to wait per URL (default: 5)",
    )
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")
    if not args.output and not args.push:
        parser.error("give --output FILE.prom and/or --push URL")
    if args.output and args.output.suffix != ".prom":
        parser.error("--output must end in .prom for the textfile collector")
    try:
        extra_labels = parse_labels(args.label)
    except ValueError as exc:
        parser.error(str(exc))

    urls = list(args.urls)
    if args.file:
        if not args.file.is_file():
            print(f"error: file not found: {args.file}", file=sys.stderr)
            return 1
        urls += read_urls(args.file)
    if not urls:
        parser.error("give at least one URL, or use --file")
    not_urls = [u for u in urls if not u.startswith(("http://", "https://"))]
    if not_urls:
        parser.error(f"not an http(s) URL: {', '.join(not_urls)}")

    results = check_all(urls, args.timeout)
    body = render_metrics(results, args.job, extra_labels, time.time())

    try:
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(body, encoding="utf-8")
        if args.push:
            push_metrics(args.push, args.job, body, args.timeout)
    except (OSError, requests.RequestException) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    down = sum(not r.up for r in results)
    print(
        f"Exported {len(results)} check(s): {down} down. "
        f"Metrics: {args.output or args.push}"
    )
    return 1 if down else 0


if __name__ == "__main__":
    sys.exit(main())
