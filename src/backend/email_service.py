"""SMTP email alert service for fake or misleading news notifications."""

import asyncio
import html
import logging
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any

from .analysis_schemas import AnalysisResult
from .config import Settings

logger = logging.getLogger(__name__)


class EmailAlertService:
    """Sends fake/misleading news alerts over SMTP without blocking the event loop."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def is_configured(self) -> bool:
        return bool(
            self.settings.smtp_host.strip()
            and self.settings.smtp_username.strip()
            and self.settings.smtp_password.get_secret_value()
        )

    @staticmethod
    def should_send_alert(analysis: AnalysisResult, *, include_unverified: bool = False) -> bool:
        """Return True when the analysis flags likely fake/misleading (or unverified if requested)."""
        if analysis.label == "Low credibility":
            return True
        if any(claim.verdict in {"False", "Misleading"} for claim in analysis.claims):
            return True
        if include_unverified:
            if analysis.label in {"Not enough evidence", "Mixed credibility"}:
                return True
            if any(claim.verdict == "Unverified" for claim in analysis.claims):
                return True
        return False

    def resolve_recipient(self, explicit_recipient: str | None = None) -> str:
        if explicit_recipient and explicit_recipient.strip():
            return explicit_recipient.strip()
        return self.settings.alert_recipient_email.strip()

    async def send_fake_news_alert(
        self,
        *,
        recipient_email: str,
        analysis: AnalysisResult,
        report_id: str,
        submitted_text: str,
    ) -> dict[str, Any]:
        recipient = recipient_email.strip()
        if not recipient:
            return {"sent": False, "recipient": None, "status": "No recipient email provided."}
        if not self.is_configured:
            logger.info("SMTP is not configured; skipping fake news alert email.")
            return {
                "sent": False,
                "recipient": recipient,
                "status": "SMTP is not configured. Set SMTP_HOST, SMTP_USERNAME, and SMTP_PASSWORD in src/backend/.env.",
            }

        message = self._build_alert_message(
            recipient=recipient,
            analysis=analysis,
            report_id=report_id,
            submitted_text=submitted_text,
        )
        return await asyncio.to_thread(self._send_message, message, recipient)

    async def send_test_email(self, recipient_email: str) -> dict[str, Any]:
        recipient = recipient_email.strip()
        if not recipient:
            return {"sent": False, "recipient": None, "status": "No recipient email provided."}
        if not self.is_configured:
            return {
                "sent": False,
                "recipient": recipient,
                "status": "SMTP is not configured. Set SMTP_HOST, SMTP_USERNAME, and SMTP_PASSWORD in src/backend/.env.",
            }

        sender = self.settings.smtp_from_email.strip() or self.settings.smtp_username.strip()
        message = EmailMessage()
        message["Subject"] = "[ClearSignal] Test fake news alert email"
        message["From"] = sender
        message["To"] = recipient
        message.set_content(
            "This is a test email from ClearSignal.\n\n"
            "Your SMTP email alert configuration is working correctly. "
            "Whenever an analysis detects False or Misleading claims (or Low credibility), "
            "an alert summary will be sent to this email address."
        )
        return await asyncio.to_thread(self._send_message, message, recipient)

    def _build_alert_message(
        self,
        *,
        recipient: str,
        analysis: AnalysisResult,
        report_id: str,
        submitted_text: str,
    ) -> EmailMessage:
        sender = self.settings.smtp_from_email.strip() or self.settings.smtp_username.strip()
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        flagged_claims = [c for c in analysis.claims if c.verdict in {"False", "Misleading"}]
        claims_heading = "Flagged Claims"
        if not flagged_claims and analysis.claims:
            flagged_claims = list(analysis.claims)
            claims_heading = "Checked Claims (Unverified / Needs Verification)"
        score_text = f"{analysis.score}/100" if analysis.score is not None else "Not enough evidence"
        excerpt = submitted_text.strip()[:500]
        if len(submitted_text.strip()) > 500:
            excerpt += "..."

        plain_lines = [
            "ClearSignal Fake / Misleading News Alert",
            "========================================",
            f"Time: {timestamp}",
            f"Report ID: {report_id}",
            f"Credibility Score: {score_text} ({analysis.label})",
            "",
            "Summary:",
            analysis.summary,
            "",
        ]
        if flagged_claims:
            plain_lines.append(f"{claims_heading}:")
            for idx, claim in enumerate(flagged_claims, start=1):
                plain_lines.append(f"{idx}. [{claim.verdict}] {claim.text}")
                plain_lines.append(f"   Reason: {claim.reasoning}")
                for src in claim.sources[:3]:
                    plain_lines.append(f"   Source: {src.title} - {src.url}")
                plain_lines.append("")
        plain_lines.extend([
            "Submitted Text Excerpt:",
            excerpt,
            "",
            "Note: This automated alert is an evidence-informed aid. Always inspect the cited sources before concluding.",
        ])

        html_claims = ""
        if flagged_claims:
            items = []
            for claim in flagged_claims:
                badge_color = "#dc2626" if claim.verdict == "False" else ("#d97706" if claim.verdict == "Misleading" else "#64748b")
                sources_html = ""
                if claim.sources:
                    src_links = "".join(
                        f'<li><a href="{html.escape(src.url, quote=True)}">{html.escape(src.title)}</a></li>'
                        for src in claim.sources[:3]
                    )
                    sources_html = f'<ul style="margin:6px 0 0 18px;padding:0;">{src_links}</ul>'
                items.append(
                    f'<div style="margin-bottom:12px;padding:10px 12px;border-left:4px solid {badge_color};background:#f8fafc;">'
                    f'<strong>[{html.escape(claim.verdict)}]</strong> {html.escape(claim.text)}'
                    f'<div style="margin-top:4px;color:#334155;font-size:13px;">{html.escape(claim.reasoning)}</div>'
                    f"{sources_html}</div>"
                )
            html_claims = f"<h3 style='margin:16px 0 8px;'>{html.escape(claims_heading)}</h3>{''.join(items)}"

        html_body = f"""\
<html>
  <body style="font-family:Arial,sans-serif;color:#0f172a;line-height:1.5;">
    <h2 style="margin:0 0 6px;color:#b91c1c;">ClearSignal Fake / Misleading News Alert</h2>
    <p style="margin:0 0 12px;color:#475569;font-size:13px;">
      Time: {html.escape(timestamp)} &middot; Report ID: {html.escape(report_id)}
    </p>
    <p style="margin:0 0 10px;">
      <strong>Credibility Score:</strong> {html.escape(score_text)} ({html.escape(analysis.label)})
    </p>
    <p style="margin:0 0 12px;"><strong>Summary:</strong> {html.escape(analysis.summary)}</p>
    {html_claims}
    <h3 style="margin:16px 0 6px;">Submitted Text Excerpt</h3>
    <blockquote style="margin:0 0 16px;padding:10px 12px;background:#f1f5f9;border-radius:4px;font-size:13px;color:#334155;">
      {html.escape(excerpt)}
    </blockquote>
    <p style="font-size:12px;color:#64748b;">
      This automated alert is an evidence-informed aid. Always inspect the cited sources before drawing conclusions.
    </p>
  </body>
</html>
"""

        message = EmailMessage()
        message["Subject"] = f"[ClearSignal Alert] {analysis.label} — possible fake/misleading news detected"
        message["From"] = sender
        message["To"] = recipient
        message.set_content("\n".join(plain_lines))
        message.add_alternative(html_body, subtype="html")
        return message

    def _send_message(self, message: EmailMessage, recipient: str) -> dict[str, Any]:
        host = self.settings.smtp_host.strip()
        port = self.settings.smtp_port
        username = self.settings.smtp_username.strip()
        password = self.settings.smtp_password.get_secret_value()
        try:
            if port == 465:
                context = ssl.create_default_context()
                with smtplib.SMTP_SSL(host, port, timeout=15, context=context) as server:
                    server.login(username, password)
                    server.send_message(message)
            else:
                with smtplib.SMTP(host, port, timeout=15) as server:
                    if self.settings.smtp_use_tls:
                        context = ssl.create_default_context()
                        server.starttls(context=context)
                    server.login(username, password)
                    server.send_message(message)
            logger.info("Sent fake news alert email successfully.")
            return {"sent": True, "recipient": recipient, "status": f"Alert email sent to {recipient}."}
        except (smtplib.SMTPException, OSError) as exc:
            logger.warning("Failed to send alert email (%s).", type(exc).__name__)
            return {
                "sent": False,
                "recipient": recipient,
                "status": "Could not send alert email. Check SMTP_HOST, SMTP_PORT, SMTP_USERNAME, and SMTP_PASSWORD.",
            }

