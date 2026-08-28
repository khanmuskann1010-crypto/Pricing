"""
Tests mock smtplib entirely -- no real network/credentials involved, and
no risk of a test suite run ever sending a real email.
"""

from unittest.mock import MagicMock, patch

from app import email_utils


def test_skips_silently_when_smtp_password_unset(monkeypatch):
    monkeypatch.setattr(email_utils, "SMTP_PASSWORD", "")
    with patch("smtplib.SMTP") as mock_smtp:
        sent = email_utils.send_lead_notification("prospect@example.com", "Back-Office as a Service", 42)
    assert sent is False
    mock_smtp.assert_not_called()  # never even tries to connect without credentials


def test_sends_when_configured(monkeypatch):
    monkeypatch.setattr(email_utils, "SMTP_PASSWORD", "app-password-123")
    monkeypatch.setattr(email_utils, "NOTIFY_EMAIL", "owner@example.com")

    mock_server = MagicMock()
    mock_smtp_cm = MagicMock()
    mock_smtp_cm.__enter__.return_value = mock_server
    with patch("smtplib.SMTP", return_value=mock_smtp_cm) as mock_smtp:
        sent = email_utils.send_lead_notification("prospect@example.com", "Back-Office as a Service", 42)

    assert sent is True
    mock_smtp.assert_called_once()
    mock_server.starttls.assert_called_once()
    mock_server.login.assert_called_once()
    mock_server.send_message.assert_called_once()
    sent_msg = mock_server.send_message.call_args[0][0]
    assert sent_msg["To"] == "owner@example.com"
    assert "Back-Office as a Service" in sent_msg["Subject"]
    body = sent_msg.get_content()
    assert "prospect@example.com" in body
    assert "Estimate #42" in body


def test_handles_missing_estimate_id():
    """estimate_id can be None (lead not tied to a specific estimate) -- must not crash the message body."""
    with patch.object(email_utils, "SMTP_PASSWORD", "x"):
        mock_server = MagicMock()
        mock_cm = MagicMock()
        mock_cm.__enter__.return_value = mock_server
        with patch("smtplib.SMTP", return_value=mock_cm):
            sent = email_utils.send_lead_notification("prospect@example.com", "Some Service", None)
        assert sent is True
        body = mock_server.send_message.call_args[0][0].get_content()
        assert "no estimate linked" in body


def test_fails_soft_on_smtp_error(monkeypatch):
    """A bad password, network error, or provider rejection must never raise -- just return False."""
    monkeypatch.setattr(email_utils, "SMTP_PASSWORD", "wrong-password")
    with patch("smtplib.SMTP", side_effect=OSError("connection refused")):
        sent = email_utils.send_lead_notification("prospect@example.com", "Some Service", 1)
    assert sent is False  # no exception propagated
