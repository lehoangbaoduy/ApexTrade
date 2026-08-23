from dataclasses import dataclass

import httpx

from app.core.settings import get_settings

RESEND_API_URL = "https://api.resend.com/emails"
FROM_ADDRESS = "ApexTrade <noreply@apextrade.local>"


@dataclass(frozen=True)
class EmailDeliveryResult:
    delivered: bool
    degraded_reason: str | None = None


async def send_password_reset_email(to: str, reset_url: str) -> EmailDeliveryResult:
    """PRD §23.3 / handoff M2: a real degraded path when RESEND_API_KEY is
    unset, rather than crashing — the caller (forgot-password endpoint) still
    creates the reset token either way; only email delivery is affected."""
    settings = get_settings()
    if not settings.resend_api_key:
        return EmailDeliveryResult(delivered=False, degraded_reason="RESEND_API_KEY not configured")

    async with httpx.AsyncClient() as client:
        response = await client.post(
            RESEND_API_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={
                "from": FROM_ADDRESS,
                "to": [to],
                "subject": "Reset your ApexTrade password",
                "html": f'<p>Reset your password: <a href="{reset_url}">{reset_url}</a></p>',
            },
        )

    if response.status_code >= 400:
        return EmailDeliveryResult(delivered=False, degraded_reason=f"Resend API error {response.status_code}")

    return EmailDeliveryResult(delivered=True)
