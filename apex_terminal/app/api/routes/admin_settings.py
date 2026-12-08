"""
Admin settings: let each user enter their own credentials from the dashboard.

Rules:
  * Local only: requests must come from this machine (loopback). The cross-site origin guard
    (app/core/origin_guard.py) also applies, so other websites cannot call this either.
  * Secrets are write-only: GET reports only whether a secret is set, never its value.
  * Values are written to apex_terminal/.env (the user's own, git-ignored file) and applied
    to the running app; saving all four Angel One values starts a login right away.
  * Turning LIVE_TRADING_ENABLED on requires the exact confirmation phrase.
"""
import asyncio
import pathlib
import re
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.core.config import settings

router = APIRouter()

ENV_PATH = pathlib.Path(__file__).resolve().parents[3] / ".env"      # apex_terminal/.env
LIVE_CONFIRMATION = "I UNDERSTAND REAL MONEY IS AT RISK"
LOOPBACK = {"127.0.0.1", "::1", "localhost"}

FIELDS: Dict[str, Dict[str, Any]] = {
    "ANGEL_API_KEY":       {"group": "angel", "type": "str", "secret": True,  "label": "API key"},
    "ANGEL_CLIENT_CODE":   {"group": "angel", "type": "str", "secret": False, "label": "Client code"},
    "ANGEL_MPIN":          {"group": "angel", "type": "str", "secret": True,  "label": "MPIN (4-digit login PIN)"},
    "ANGEL_TOTP_SECRET":   {"group": "angel", "type": "str", "secret": True,  "label": "TOTP secret (text key)"},
    "KITE_API_KEY":        {"group": "kite",  "type": "str", "secret": True,  "label": "API key"},
    "KITE_API_SECRET":     {"group": "kite",  "type": "str", "secret": True,  "label": "API secret"},
    "PAPER_TRADING":       {"group": "trading", "type": "bool", "secret": False, "label": "Paper trading on live data"},
    "PAPER_CAPITAL":       {"group": "trading", "type": "float", "secret": False, "label": "Paper capital (₹)"},
    "PAPER_SYMBOLS":       {"group": "trading", "type": "str", "secret": False, "label": "Paper symbols (comma-separated, empty = default)"},
    "EVENT_FILTER":        {"group": "trading", "type": "bool", "secret": False, "label": "Skip entries on RBI/CPI/results days"},
    "LIVE_TRADING_ENABLED": {"group": "danger", "type": "bool", "secret": False, "label": "Allow REAL orders through Kite"},
}


class SettingsUpdate(BaseModel):
    values: Dict[str, Optional[str]]          # "" clears a value; omitted keys are left unchanged
    confirm_live: Optional[str] = None


def _require_local(request: Request) -> None:
    host = request.client.host if request.client else ""
    if host not in LOOPBACK:
        raise HTTPException(403, "settings can only be changed from this computer")


def _current(key: str) -> Any:
    return getattr(settings, key, None)


def _view() -> dict:
    from app.core.dev_state import dev_state
    from app.services.data_ingestion.angel_session import angel_session, credentials_from_settings
    out = {}
    for key, meta in FIELDS.items():
        v = _current(key)
        item = {**meta, "set": v not in (None, "", False) or meta["type"] in ("bool", "float")}
        if not meta["secret"]:
            item["value"] = v
        out[key] = item
    return {
        "fields": out,
        "status": {
            "angel_configured": credentials_from_settings() is not None,
            "angel_connected": bool(dev_state.angel_authenticated),
            "angel_error": angel_session.last_error,
            "live_trading_enabled": bool(settings.LIVE_TRADING_ENABLED),
            "env_file": str(ENV_PATH),
        },
        "live_confirmation_phrase": LIVE_CONFIRMATION,
    }


def _parse(key: str, raw: Optional[str]) -> Any:
    kind = FIELDS[key]["type"]
    raw = (raw or "").strip()
    if kind == "bool":
        if raw.lower() not in ("true", "false"):
            raise HTTPException(422, f"{key} must be true or false")
        return raw.lower() == "true"
    if kind == "float":
        try:
            v = float(raw)
        except ValueError:
            raise HTTPException(422, f"{key} must be a number")
        if v <= 0:
            raise HTTPException(422, f"{key} must be positive")
        return v
    if "\n" in raw or "\r" in raw:
        raise HTTPException(422, f"{key} must be a single line")
    return raw or None


def _write_env(updates: Dict[str, Any]) -> None:
    lines = ENV_PATH.read_text().splitlines() if ENV_PATH.exists() else []
    for key, value in updates.items():
        text = "" if value is None else ("true" if value is True else "false" if value is False else str(value))
        pat = re.compile(rf"^\s*#?\s*{re.escape(key)}\s*=")
        for i, line in enumerate(lines):
            if pat.match(line):
                lines[i] = f"{key}={text}"
                break
        else:
            lines.append(f"{key}={text}")
    ENV_PATH.write_text("\n".join(lines) + "\n")
    try:
        ENV_PATH.chmod(0o600)          # owner-only on macOS/Linux; ignored on Windows
    except OSError:
        pass


@router.get("")
async def get_settings(request: Request) -> dict:
    _require_local(request)
    return _view()


@router.put("")
async def update_settings(body: SettingsUpdate, request: Request) -> dict:
    _require_local(request)
    unknown = [k for k in body.values if k not in FIELDS]
    if unknown:
        raise HTTPException(422, f"unknown setting(s): {', '.join(unknown)}")
    updates = {k: _parse(k, v) for k, v in body.values.items()}
    if updates.get("LIVE_TRADING_ENABLED") is True and body.confirm_live != LIVE_CONFIRMATION:
        raise HTTPException(422, f'to enable real orders, type exactly: "{LIVE_CONFIRMATION}"')
    _write_env(updates)
    for k, v in updates.items():
        setattr(settings, k, v)
    if any(k.startswith("ANGEL_") for k in updates):
        from app.services.data_ingestion.angel_session import angel_session, credentials_from_settings
        creds = credentials_from_settings()
        if creds is not None:
            asyncio.create_task(angel_session.login(creds))     # connect now, no restart needed
    return _view()
