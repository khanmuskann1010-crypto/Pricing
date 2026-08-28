"""
Lead-notification email (Section 14: the free benchmark's CTA into a
commercial next step -- this is what actually gets a human's attention
when someone requests a deeper benchmark).

Fails soft by design: notification email is a nice-to-have, not core to
lead capture. A lead is written to the database regardless of whether
this succeeds -- see routers/leads.py, which calls this *after* the
Lead row is already committed. If SMTP_PASSWORD isn't configured, or
the send fails for any reason (bad credentials, network, provider
rejects it), this logs to stdout and returns -- it never raises, and it
never blocks or fails the lead-capture request itself.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.config import NOTIFY_EMAIL, SMTP_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USERNAME

logger = logging.getLogger(__name__)


def send_lead_notification(lead_email: str, service_name: str, estimate_id: int | None) -> bool:
    """Best-effort notification to NOTIFY_EMAIL that a new lead came in.
    Returns True if sent, False if skipped or failed (never raises)."""
    if not SMTP_PASSWORD:
        logger.info(
            "Lead captured (%s, service=%s) -- SMTP_PASSWORD not configured, skipping email notification. "
            "See .env.example to enable this.",
            lead_email, service_name,
        )
        return False

    msg = EmailMessage()
    msg["Subject"] = f"New pricing benchmark lead: {service_name}"
    msg["From"] = SMTP_FROM
    msg["To"] = NOTIFY_EMAIL
    estimate_line = f"Estimate #{estimate_id}" if estimate_id is not None else "(no estimate linked)"
    msg.set_content(
        f"New lead from the B2B Pricing Intelligence questionnaire.\n\n"
        f"Email: {lead_email}\n"
        f"Service: {service_name}\n"
        f"{estimate_line}\n"
    )

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception:
        # Never let an email provider outage or bad credentials break lead
        # capture -- the lead is already saved by the time this runs.
        logger.exception("Failed to send lead notification email for %s", lead_email)
        return False
