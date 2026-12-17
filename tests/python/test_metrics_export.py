import pytest
import requests

from python.monitoring.health_check import Result
from python.monitoring.metrics_export import (
    escape_label,
    format_labels,
    main,
    parse_labels,
    push_metrics,
    render_metrics,
)


def make_result(url="https://a.test", up=True, status=200, seconds=0.05):
    return Result(url, up, status, seconds)


def test_escape_label_handles_backslash_quote_and_newline():
    assert escape_label('a\\b"c\nd') == 'a\\\\b\\"c\\nd'


def test_format_labels_orders_job_first_and_escapes_values():
    assert format_labels("job", {"env": 'p"r\nod'}) == 'job="job",env="p\\"r\\nod"'


def test_render_metrics_emits_gauges_for_each_result():
    body = render_metrics(
        [make_result(), make_result("https://b.test", up=False, status=503)],
        "edge",
        {"env": "prod"},
        1700000000.0,
    )

    assert 'toolkit_url_up{job="edge",env="prod",url="https://a.test"} 1' in body
    assert 'toolkit_url_up{job="edge",env="prod",url="https://b.test"} 0' in body
    assert (
        'toolkit_url_http_status_code{job="edge",env="prod",url="https://b.test"} 503'
        in body
    )
    assert (
        'toolkit_url_check_duration_seconds{job="edge",env="prod",url="https://a.test"} 0.050000'
        in body
    )
    assert (
        'toolkit_export_last_run_timestamp_seconds{job="edge",env="prod"} 1700000000.000'
        in body
    )
    assert body.count("# TYPE") == 4


def test_render_metrics_reports_missing_status_as_minus_one():
    body = render_metrics(
        [Result("https://a.test", False, None, 0.1, "Timeout")], "j", {}, 1.0
    )
    assert 'toolkit_url_http_status_code{job="j",url="https://a.test"} -1' in body


def test_parse_labels_accepts_pairs_and_rejects_bad_input():
    assert parse_labels(["env=prod", "region=eu west"]) == {
        "env": "prod",
        "region": "eu west",
    }
    with pytest.raises(ValueError, match="NAME=value"):
        parse_labels(["envprod"])
    with pytest.raises(ValueError, match="reserved"):
        parse_labels(["job=x"])
    with pytest.raises(ValueError, match="reserved"):
        parse_labels(["url=x"])


def test_push_metrics_posts_to_job_grouping(monkeypatch):
    calls = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

    def fake_post(url, data, timeout):
        calls.update(url=url, data=data, timeout=timeout)
        return FakeResponse()

    monkeypatch.setattr("python.monitoring.metrics_export.requests.post", fake_post)

    push_metrics("http://push.example:9091/", "my job", "body", 3.0)

    assert calls["url"] == "http://push.example:9091/metrics/job/my%20job"
    assert calls["data"] == b"body"
    assert calls["timeout"] == 3.0


def test_main_writes_prom_file_and_exits_zero_when_up(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "python.monitoring.metrics_export.check_all",
        lambda urls, timeout: [make_result(u) for u in urls],
    )
    output = tmp_path / "toolkit.prom"

    assert main(["https://a.test", "-o", str(output)]) == 0
    assert "toolkit_url_up" in output.read_text()


def test_main_exits_one_when_any_url_is_down(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "python.monitoring.metrics_export.check_all",
        lambda urls, timeout: [
            make_result(urls[0]),
            Result(urls[1], False, 500, 0.1, "HTTP 500"),
        ],
    )
    output = tmp_path / "toolkit.prom"

    assert main(["https://a.test", "https://b.test", "-o", str(output)]) == 1


def test_main_requires_output_or_push(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["https://a.test"])
    assert exc.value.code == 2


def test_main_rejects_non_prom_extension(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["https://a.test", "-o", str(tmp_path / "out.txt")])
    assert exc.value.code == 2


def test_main_pushes_and_reports_push_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(
        "python.monitoring.metrics_export.check_all",
        lambda urls, timeout: [make_result(u) for u in urls],
    )

    def failing_post(*_args, **_kwargs):
        raise requests.ConnectionError("refused")

    monkeypatch.setattr("python.monitoring.metrics_export.requests.post", failing_post)

    assert main(["https://a.test", "--push", "http://localhost:9091"]) == 1
