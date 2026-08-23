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
