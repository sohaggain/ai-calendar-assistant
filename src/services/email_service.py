"""
Sends a booking confirmation email to the organizer once the calendar
event has been created.

Uses plain SMTP (works with Gmail App Passwords, SendGrid, Postmark, SES
SMTP endpoint, etc.) rather than the Gmail API, to keep the credential
surface small and swappable. If SMTP settings are not configured, the
service logs and skips sending rather than failing the whole booking flow
(the calendar invite itself already notifies the attendee).
"""

import smtplib
from email.message import EmailMessage

from tenacity import retry, stop_after_attempt, wait_exponential

from src.config import get_settings
from src.models.schemas import CalendarEvent
from src.utils.logger import get_logger

logger = get_logger(__name__)


class EmailServiceError(Exception):
    pass


class EmailService:
    def __init__(self):
        self._settings = get_settings()

    def _is_configured(self) -> bool:
        s = self._settings
        return bool(s.smtp_host and s.smtp_username and s.smtp_password and s.smtp_from_address)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=6), reraise=True)
    def _send(self, message: EmailMessage) -> None:
        s = self._settings
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as server:
            if s.smtp_use_tls:
                server.starttls()
            server.login(s.smtp_username, s.smtp_password)
            server.send_message(message)

    def send_booking_confirmation(
        self,
        to_address: str,
        event: CalendarEvent,
        organizer_name: str = "Sohag Gain",
    ) -> bool:
        if not self._is_configured():
            logger.warning("SMTP not configured; skipping confirmation email (calendar invite still sent).")
            return False

        msg = EmailMessage()
        msg["Subject"] = f"Meeting Confirmed: {event.summary}"
        msg["From"] = self._settings.smtp_from_address
        msg["To"] = to_address
        msg.set_content(
            f"Hi,\n\n"
            f"Your meeting has been confirmed:\n\n"
            f"Title: {event.summary}\n"
            f"Start: {event.start.strftime('%A, %d %B %Y at %I:%M %p %Z')}\n"
            f"End:   {event.end.strftime('%I:%M %p %Z')}\n"
            f"Attendee: {event.attendee_email or 'N/A'}\n"
            f"Calendar link: {event.html_link or 'N/A'}\n\n"
            f"Booked automatically by AI Calendar Assistant on behalf of {organizer_name}."
        )

        try:
            self._send(msg)
            logger.info("Confirmation email sent to %s", to_address)
            return True
        except Exception as exc:
            logger.error("Failed to send confirmation email: %s", exc)
            raise EmailServiceError(str(exc)) from exc
