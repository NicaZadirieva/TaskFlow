from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app.invitation.mail import send_invitation
from app.invitation.schema import InviteToTaskRequest
from app.shared.settings import settings


@pytest.mark.parametrize(
    "change",
    [
        {"email": "invalid"},
        {"role_in_task": "   "},
        {"role_in_task": "a" * 16},
        {"planned": -1},
        {"planned": "10000.00"},
    ],
)
def test_invalid_invitation_payload_is_rejected(change):
    with pytest.raises(ValidationError):
        InviteToTaskRequest.model_validate(
            {
                "task_id": 1,
                "email": "person@example.com",
                "role_in_task": "Backend",
                **change,
            }
        )


def test_email_uses_configured_public_url_and_tls(monkeypatch):
    smtp_factory = MagicMock()
    monkeypatch.setattr("app.invitation.mail.smtplib.SMTP", smtp_factory)
    monkeypatch.setattr(settings, "FRONTEND_URL", "https://taskflow.example.com/")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_FROM", "taskflow@example.com")
    monkeypatch.setattr(settings, "SMTP_USER", "sender")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "test-password")
    monkeypatch.setattr(settings, "SMTP_STARTTLS", True)
    send_invitation("recipient@example.com", "test-token")
    smtp_factory.assert_called_once_with("smtp.example.com", 587, timeout=15)
    smtp = smtp_factory.return_value.__enter__.return_value
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with("sender", "test-password")
    message = smtp.send_message.call_args.args[0]
    assert message["To"] == "recipient@example.com"
    assert (
        "https://taskflow.example.com/login/invitation?token=test-token"
        in message.get_content()
    )
