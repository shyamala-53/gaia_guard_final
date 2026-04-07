"""Flask configuration for GaiaGuard Telangana (loads from environment)."""

import os
from pathlib import Path

from dotenv import load_dotenv

_flask_dir = Path(__file__).resolve().parent.parent
_repo_root = _flask_dir.parent.parent

# Repo-root .env (same as FastAPI), then optional backend/flask/.env overrides.
# Force override so stale shell/session vars (e.g. old GEE_PROJECT) don't persist.
if (_repo_root / ".env").is_file():
    load_dotenv(_repo_root / ".env", override=True)
if (_flask_dir / ".env").is_file():
    load_dotenv(_flask_dir / ".env", override=True)


class Config:
    """Application configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-change-in-production")
    # Admin-only API: set ADMIN_API_TOKEN in production
    ADMIN_API_TOKEN = os.environ.get("ADMIN_API_TOKEN", "dev-admin-token")

    # Telangana bounds (India) — reject analysis outside this box
    TELANGANA_MIN_LAT = float(os.environ.get("TELANGANA_MIN_LAT", "15.8"))
    TELANGANA_MAX_LAT = float(os.environ.get("TELANGANA_MAX_LAT", "19.9"))
    TELANGANA_MIN_LON = float(os.environ.get("TELANGANA_MIN_LON", "77.0"))
    TELANGANA_MAX_LON = float(os.environ.get("TELANGANA_MAX_LON", "81.5"))

    # Google Earth Engine
    GEE_ENABLED = os.environ.get("GEE_ENABLED", "false").lower() in ("1", "true", "yes")
    # Prefer explicit app vars, but also support standard Google env var names.
    GEE_PROJECT = os.environ.get("GEE_PROJECT") or os.environ.get("GOOGLE_CLOUD_PROJECT", "")
    GEE_CREDENTIALS_JSON = os.environ.get("GEE_CREDENTIALS_JSON") or os.environ.get(
        "GOOGLE_APPLICATION_CREDENTIALS", ""
    )

    # Sentinel-2
    GEE_S2_COLLECTION = os.environ.get("GEE_S2_COLLECTION", "COPERNICUS/S2_SR_HARMONIZED")

    # NDVI rules (spec): forest mask > 0.5; loss if NDVI drop exceeds threshold
    FOREST_NDVI_MIN = float(os.environ.get("FOREST_NDVI_MIN", "0.5"))
    NDVI_DROP_THRESHOLD_NORMAL = float(os.environ.get("NDVI_DROP_THRESHOLD_NORMAL", "-0.25"))
    NDVI_DROP_THRESHOLD_MONSOON = float(os.environ.get("NDVI_DROP_THRESHOLD_MONSOON", "-0.15"))
    # Monsoon months (1–12): June–September
    MONSOON_MONTHS = {6, 7, 8, 9}

    # Max length of period 1 only (p1_start .. p1_end, days inclusive)
    MAX_PERIOD_DAYS = int(os.environ.get("MAX_PERIOD_DAYS", "3"))

    # Status bands by forest loss % (within forest mask)
    STATUS_MODERATE_MIN_PCT = float(os.environ.get("STATUS_MODERATE_MIN_PCT", "2.0"))
    STATUS_CRITICAL_MIN_PCT = float(os.environ.get("STATUS_CRITICAL_MIN_PCT", "10.0"))

    # SQLite for contacts
    BASE_DIR = Path(__file__).resolve().parent.parent
    DATABASE_PATH = os.environ.get(
        "FLASK_CONTACTS_DB",
        str(BASE_DIR / "data" / "contacts.db"),
    )

    # Browser loads period preview <img> from this host (must match Flask, not Vite port)
    _public_base = os.environ.get("PUBLIC_API_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
    # Guard against common dev misconfig that produces unusable URLs in the browser.
    # (0.0.0.0 is bind-all, not a routable host from the browser.)
    PUBLIC_API_BASE_URL = _public_base.replace("0.0.0.0", "127.0.0.1")

    # Twilio (optional)
    TWILIO_ENABLED = os.environ.get("TWILIO_ENABLED", "true").lower() in ("1", "true", "yes")
    TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
    TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")
    # Optional MG… SID — use the same Messaging Service as Console "Try it" (omit from_ when set).
    TWILIO_MESSAGING_SERVICE_SID = (os.environ.get("TWILIO_MESSAGING_SERVICE_SID") or "").strip()
    # Short single-line SMS; some trial / India routes deliver this when long bodies fail DLT or segmentation.
    TWILIO_SMS_SHORT_BODY = os.environ.get("TWILIO_SMS_SHORT_BODY", "false").lower() in (
        "1",
        "true",
        "yes",
    )
    # Extra SMS recipient (E.164), e.g. +919966800341 — always notified on Illegal if Twilio sends
    ALERT_TO_NUMBER = (os.environ.get("ALERT_TO_NUMBER") or "").strip()
    # When true, SMS is logged only (no Twilio API call). Set false to deliver real SMS.
    SIMULATE_SMS = os.environ.get("SIMULATE_SMS", "true").lower() in ("1", "true", "yes")
    # Trial: set false to skip demo SQLite contacts and SMS only ALERT_TO_NUMBER (no 21608 spam).
    TWILIO_SMS_ALL_CONTACTS = os.environ.get("TWILIO_SMS_ALL_CONTACTS", "true").lower() in (
        "1",
        "true",
        "yes",
    )

    # Flask-Mail
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "localhost")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() in ("1", "true", "yes")
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@gaiaguard.local")

    # Alert simulation: if true, email is also logged only (no SMTP send)
    SIMULATE_EMAIL = os.environ.get("SIMULATE_EMAIL", "true").lower() in ("1", "true", "yes")
