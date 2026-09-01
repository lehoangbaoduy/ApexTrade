"""Redacts secrets from httpx's own request-URL log line. Spec: APEXTR-INFRA-033.

FRED and Alpha Vantage require their API key as a URL query param with no
header-auth alternative (backend/app/market/providers/fred.py, {"api_key":
...}; alpha_vantage.py, {"apikey": ...}), so httpx's own
`logger.info('HTTP Request: %s %s "%s %d %s"', method, url, ...)` call
(httpx/_client.py, logger name "httpx") logs the full request URL including
the key at INFO level -- the direct cause of a key leaking into
`docker compose logs worker` output. The provider code itself is not buggy;
both APIs simply have no header-auth alternative.
"""
import logging
from typing import Any

import httpx

_SENSITIVE_PARAM_NAMES = frozenset({"api_key", "apikey", "key", "token", "secret", "access_token"})
_REDACTED = "REDACTED"


class RedactSensitiveQueryParamsFilter(logging.Filter):
    """Rewrites any httpx.URL among a LogRecord's args, replacing sensitive
    query-param values before the record is formatted. logging.Filter.filter
    runs before the message is rendered (msg % args), so mutating
    record.args here is the standard way to redact a lazily-formatted log
    line without touching httpx's own logging call."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not record.args:
            return True
        record.args = tuple(_redact_if_url(arg) for arg in record.args)
        return True


def _redact_if_url(value: Any) -> Any:
    if not isinstance(value, httpx.URL) or not value.params:
        return value
    redacted_params = [
        (key, _REDACTED if key.lower() in _SENSITIVE_PARAM_NAMES else val)
        for key, val in value.params.multi_items()
    ]
    return value.copy_with(params=redacted_params)


def install_httpx_query_param_redaction() -> None:
    """Idempotent: safe to call from create_app() on every app construction
    (e.g. once per test) without stacking duplicate filters onto the shared
    global 'httpx' logger."""
    httpx_logger = logging.getLogger("httpx")
    if any(isinstance(f, RedactSensitiveQueryParamsFilter) for f in httpx_logger.filters):
        return
    httpx_logger.addFilter(RedactSensitiveQueryParamsFilter())
