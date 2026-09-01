import httpx


def parse_json_object(response: httpx.Response) -> tuple[dict | None, str | None]:
    """Parse a response body as a JSON object without letting a malformed
    body (invalid JSON, or valid JSON that isn't an object — e.g. an array,
    or an HTML error page served with a 200) escape as an unhandled
    exception to the caller. Returns (body, None) on success or
    (None, reason) on failure."""
    try:
        body = response.json()
    except ValueError:
        return None, "response body was not valid JSON"
    if not isinstance(body, dict):
        return None, "response body was not a JSON object"
    return body, None


def parse_json_array(response: httpx.Response) -> tuple[list | None, str | None]:
    """Same contract as parse_json_object, for endpoints (e.g. Alpaca's
    /v2/calendar) whose top-level response body is a JSON array, not an
    object."""
    try:
        body = response.json()
    except ValueError:
        return None, "response body was not valid JSON"
    if not isinstance(body, list):
        return None, "response body was not a JSON array"
    return body, None
