import httpx
import pytest

from app.notifications.resend import EmailDeliveryResult, send_password_reset_email


@pytest.mark.asyncio
async def test_send_password_reset_email_degraded_when_key_missing(monkeypatch):
    monkeypatch.setattr("app.notifications.resend.get_settings", lambda: type(
        "S", (), {"resend_api_key": None}
    )())

    result = await send_password_reset_email(to="trader@example.com", reset_url="https://x/reset?t=abc")

    assert isinstance(result, EmailDeliveryResult)
    assert result.delivered is False
    assert result.degraded_reason is not None


@pytest.mark.asyncio
async def test_send_password_reset_email_delivers_when_key_present(monkeypatch):
    monkeypatch.setattr("app.notifications.resend.get_settings", lambda: type(
        "S", (), {"resend_api_key": "test-key"}
    )())

    async def fake_post(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("POST", url), json={"id": "email-id"})

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    result = await send_password_reset_email(to="trader@example.com", reset_url="https://x/reset?t=abc")

    assert result.delivered is True
    assert result.degraded_reason is None
