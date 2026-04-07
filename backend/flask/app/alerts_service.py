"""
Multi-channel alerts for illegal forest change verification.

SMS: Twilio when configured and SIMULATE_SMS is false.
Email: Flask-Mail when SIMULATE_EMAIL is false.
Fax: always logged (simulated).
"""

from __future__ import annotations

import logging
from typing import Any

from flask_mail import Mail, Message

from app.config import Config
from app.db_contacts import list_contacts_for_region

logger = logging.getLogger(__name__)

mail = Mail()


def init_mail(app) -> None:
    """Attach Flask-Mail to app from Config."""
    app.config.setdefault("MAIL_SERVER", Config.MAIL_SERVER)
    app.config.setdefault("MAIL_PORT", Config.MAIL_PORT)
    app.config.setdefault("MAIL_USE_TLS", Config.MAIL_USE_TLS)
    app.config.setdefault("MAIL_USERNAME", Config.MAIL_USERNAME)
    app.config.setdefault("MAIL_PASSWORD", Config.MAIL_PASSWORD)
    app.config.setdefault("MAIL_DEFAULT_SENDER", Config.MAIL_DEFAULT_SENDER)
    mail.init_app(app)


def _sms(body: str, to_phone: str) -> bool:
    """
    Send SMS via Twilio when enabled. Returns True only if Twilio accepted the message.
    """
    if not Config.TWILIO_ENABLED:
        logger.info("[SMS skipped: TWILIO_ENABLED=false] to=%s", to_phone)
        return False
    if Config.SIMULATE_SMS:
        logger.info(
            "[SMS SIMULATION only — set SIMULATE_SMS=false in .env to send via Twilio] to=%s | %s",
            to_phone,
            body[:500],
        )
        return False
    try:
        from twilio.base.exceptions import TwilioRestException
        from twilio.rest import Client

        has_ms = bool(Config.TWILIO_MESSAGING_SERVICE_SID)
        if not Config.TWILIO_ACCOUNT_SID or not Config.TWILIO_AUTH_TOKEN:
            logger.warning("Twilio SID/token missing; logging SMS instead")
            logger.info("[SMS FALLBACK LOG] to=%s | %s", to_phone, body[:500])
            return False
        if not has_ms and not Config.TWILIO_FROM_NUMBER:
            logger.warning("Set TWILIO_FROM_NUMBER or TWILIO_MESSAGING_SERVICE_SID")
            logger.info("[SMS FALLBACK LOG] to=%s | %s", to_phone, body[:500])
            return False
        client = Client(Config.TWILIO_ACCOUNT_SID, Config.TWILIO_AUTH_TOKEN)
        payload: dict[str, Any] = {
            "body": body[:1600],
            "to": to_phone,
        }
        if has_ms:
            payload["messaging_service_sid"] = Config.TWILIO_MESSAGING_SERVICE_SID
        else:
            payload["from_"] = Config.TWILIO_FROM_NUMBER
        msg = client.messages.create(**payload)
        logger.info(
            "SMS accepted by Twilio to=%s sid=%s status=%s (check Console if delivery fails)",
            to_phone,
            getattr(msg, "sid", ""),
            getattr(msg, "status", ""),
        )
        return True
    except TwilioRestException as exc:
        # 21608: trial account, destination not in verified caller IDs
        if getattr(exc, "code", None) == 21608:
            logger.warning(
                "SMS blocked for %s (Twilio trial: verify this number in Console > "
                "Phone Numbers > Verified Caller IDs, or upgrade the account). "
                "See https://www.twilio.com/docs/errors/21608",
                to_phone,
            )
        else:
            logger.error("SMS Twilio error for %s: %s", to_phone, exc)
        return False
    except Exception:
        logger.exception("SMS send failed for %s", to_phone)
        return False


def _email(subject: str, body: str, to_email: str, recipient_name: str) -> None:
    if Config.SIMULATE_EMAIL:
        logger.info(
            "[EMAIL SIMULATION] to=%s (%s) subject=%s | %s",
            to_email,
            recipient_name,
            subject,
            body[:800],
        )
        return
    try:
        msg = Message(
            subject=subject,
            recipients=[to_email],
            body=body,
        )
        mail.send(msg)
        logger.info("Email sent to %s", to_email)
    except Exception:
        logger.exception("Email send failed for %s", to_email)


def _fax_log(fax_number: str, body: str) -> None:
    """Fax is simulated per requirements (log only)."""
    logger.info(
        "[FAX SIMULATION] number=%s | payload=%s",
        fax_number or "(none)",
        body[:600],
    )


def send_illegal_alerts(analysis: dict[str, Any]) -> dict[str, Any]:
    """
    Notify all contact roles for the region. Only call for illegal verification.
    Returns counts and channels used.
    """
    region_slug = analysis.get("region_slug") or ""
    contacts = list_contacts_for_region(region_slug)
    summary: dict[str, Any] = {
        "region_slug": region_slug,
        "sms": 0,
        "sms_delivered": 0,
        "sms_failed": 0,
        "email": 0,
        "fax": 0,
        "contacts_notified": len(contacts),
    }

    subject = f"[GaiaGuard Telangana] Illegal forest change alert — {region_slug}"
    body = (
        f"Illegal forest change verified.\n"
        f"Region: {analysis.get('region_name', region_slug)}\n"
        f"Loss %: {analysis.get('loss_percent')}\n"
        f"Status: {analysis.get('status')}\n"
        f"Analysis ID: {analysis.get('analysis_id')}\n"
        f"Simulated GEE: {analysis.get('simulated')}\n"
    )
    sms_text = f"{subject}\n{body}"
    if Config.TWILIO_SMS_SHORT_BODY:
        aid = str(analysis.get("analysis_id") or "")[:12]
        sms_text = (
            f"GaiaGuard ILLEGAL alert: {analysis.get('region_name', region_slug)} "
            f"loss {analysis.get('loss_percent')}% ref {aid}"
        )[:480]

    phones_sent: set[str] = set()

    if not Config.TWILIO_SMS_ALL_CONTACTS and Config.TWILIO_ENABLED and not Config.SIMULATE_SMS:
        logger.info(
            "TWILIO_SMS_ALL_CONTACTS=false: skipping SMS to SQLite demo contacts; "
            "only ALERT_TO_NUMBER will be texted (%s)",
            (Config.ALERT_TO_NUMBER or "(not set)").strip() or "(not set)",
        )

    for c in contacts:
        role = c.get("role", "")
        name = c.get("name", "")
        phone = (c.get("phone") or "").strip()
        email_addr = (c.get("email") or "").strip()
        fax = (c.get("fax") or "").strip()

        if phone:
            phones_sent.add(phone)
            if not Config.TWILIO_SMS_ALL_CONTACTS:
                continue
            ok = _sms(sms_text, phone)
            if ok:
                summary["sms_delivered"] += 1
            elif Config.TWILIO_ENABLED and not Config.SIMULATE_SMS:
                summary["sms_failed"] += 1
        if email_addr:
            _email(subject, f"Dear {name},\n\n{body}", email_addr, name)
            summary["email"] += 1
        if fax:
            _fax_log(fax, f"FAX to {name} ({role}):\n{body}")
            summary["fax"] += 1

    extra = (Config.ALERT_TO_NUMBER or "").strip()
    if extra:
        send_extra = (not Config.TWILIO_SMS_ALL_CONTACTS) or (extra not in phones_sent)
        if send_extra:
            ok = _sms(sms_text, extra)
            if ok:
                summary["sms_delivered"] += 1
            elif Config.TWILIO_ENABLED and not Config.SIMULATE_SMS:
                summary["sms_failed"] += 1

    summary["sms"] = summary["sms_delivered"]

    summary["sms_delivery"] = (
        "disabled_twilio"
        if not Config.TWILIO_ENABLED
        else ("simulated_log_only" if Config.SIMULATE_SMS else "twilio_live")
    )

    logger.info("Alert dispatch complete: %s", summary)
    return summary
