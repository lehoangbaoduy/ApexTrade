"""Redacts secrets from httpx's own request-URL log line. Spec: APEXTR-INFRA-033.

FRED and Alpha Vantage require their API key as a URL query param with no
header-auth alternative, so httpx._client's `logger.info('HTTP Request: %s
%s "%s %d %s"', method, url, http_version, status, reason)` call (httpx's own
code, confirmed at backend/.venv/lib/*/site-packages/httpx/_client.py) logs
the full request URL including the key at INFO level -- this is how a key
leaks into `docker compose logs worker` output.
"""
import logging

import httpx

from app.core.logging import RedactSensitiveQueryParamsFilter, install_httpx_query_param_redaction


def _httpx_style_record(url: httpx.URL) -> logging.LogRecord:
    return logging.LogRecord(
        name="httpx", level=logging.INFO, pathname=__file__, lineno=1,
        msg='HTTP Request: %s %s "%s %d %s"',
        args=("GET", url, "HTTP/1.1", 200, "OK"), exc_info=None,
    )


def test_redacts_fred_api_key_from_the_logged_url():
    url = httpx.URL(
        "https://api.stlouisfed.org/fred/series/observations",
        params={"series_id": "GDP", "api_key": "sk-real-fred-secret", "file_type": "json"},
    )
    record = _httpx_style_record(url)

    RedactSensitiveQueryParamsFilter().filter(record)

    logged_url = str(record.args[1])
    assert "sk-real-fred-secret" not in logged_url
    assert "series_id=GDP" in logged_url


def test_redacts_alpha_vantage_apikey_from_the_logged_url():
    url = httpx.URL(
        "https://www.alphavantage.co/query",
        params={"function": "EARNINGS_CALENDAR", "apikey": "real-av-secret-key"},
    )
    record = _httpx_style_record(url)

    RedactSensitiveQueryParamsFilter().filter(record)

    assert "real-av-secret-key" not in str(record.args[1])


def test_leaves_urls_with_no_sensitive_params_unchanged():
    url = httpx.URL("https://data.alpaca.markets/v2/stocks/AAPL/bars", params={"timeframe": "1Day", "limit": "100"})
    record = _httpx_style_record(url)

    RedactSensitiveQueryParamsFilter().filter(record)

    assert str(record.args[1]) == str(url)


def test_leaves_non_httpx_records_unchanged():
    record = logging.LogRecord(
        name="app.somewhere", level=logging.INFO, pathname=__file__, lineno=1,
        msg="plain message %s", args=("hello",), exc_info=None,
    )

    result = RedactSensitiveQueryParamsFilter().filter(record)

    assert result is True
    assert record.args == ("hello",)


def test_filter_is_a_noop_when_the_record_has_no_args():
    record = logging.LogRecord(
        name="httpx", level=logging.INFO, pathname=__file__, lineno=1,
        msg="no args here", args=None, exc_info=None,
    )

    assert RedactSensitiveQueryParamsFilter().filter(record) is True


def test_install_is_idempotent_and_attaches_exactly_one_filter_instance():
    httpx_logger = logging.getLogger("httpx")
    # Reset first: logging.getLogger("httpx") is a global singleton, and
    # app.main's own module-level `app = create_app()` may already have
    # installed the filter as a side effect of an earlier test importing it.
    httpx_logger.filters = [f for f in httpx_logger.filters if not isinstance(f, RedactSensitiveQueryParamsFilter)]

    install_httpx_query_param_redaction()
    install_httpx_query_param_redaction()

    matching = [f for f in httpx_logger.filters if isinstance(f, RedactSensitiveQueryParamsFilter)]
    assert len(matching) == 1
