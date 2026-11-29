from unittest.mock import Mock

from rss_to_email.config import EmailConfig
from rss_to_email.email_sender import send_digest


def test_send_digest_uses_resend(monkeypatch) -> None:
    send = Mock(return_value={"id": "email_123"})
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    monkeypatch.setattr("rss_to_email.email_sender.resend.Emails.send", send)

    response = send_digest(
        EmailConfig.model_validate({"to": "me@example.com", "from": "rss@example.com", "subject": "Digest"}),
        "<p>Hello</p>",
        "Example: 2 new posts",
    )

    assert response == {"id": "email_123"}
    send.assert_called_once_with(
        {
            "from": "rss@example.com",
            "to": ["me@example.com"],
            "subject": "Example: 2 new posts",
            "html": "<p>Hello</p>",
        }
    )
