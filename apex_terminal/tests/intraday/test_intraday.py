from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import settings
from app.services.data_ingestion import angel_session as sess
from app.services.data_ingestion.angel_feed import angel_feed

from .conftest import FakeSmart

IST = timezone(timedelta(hours=5, minutes=30))


# ---- symbol lookup (the old code compared "SBIN" with "SBIN-EQ" and found nothing) ----

@pytest.mark.parametrize("symbol,token", [
    ("SBIN", "3045"), ("sbin", "3045"), ("RELIANCE", "2885"), ("ODDCO", "9999"),
    ("NIFTY 50", "99926000"), ("Nifty  50", "99926000"), ("NIFTY", "99926000"),
    ("NIFTY BANK", "99926009"), ("BANKNIFTY", "99926009"),
])
def test_resolve_token(symbol, token):
    assert angel_feed._resolve_token(symbol) == token


def test_unknown_and_non_nse_rows_ignored():
    assert angel_feed._resolve_token("NOPE") is None
    assert angel_feed._resolve_token("SBIN26DECFUT") is None


# ---- candles route --------------------------------------------------------------

@pytest.mark.asyncio
async def test_candles_503_when_not_logged_in(client):
    r = await client.get("/api/v1/intraday/candles", params={"symbol": "SBIN", "interval": "1m"})
    assert r.status_code == 503


@pytest.mark.asyncio
async def test_candles_parsed_to_unix_seconds(client, logged_in):
    smart = logged_in()
    r = await client.get("/api/v1/intraday/candles", params={"symbol": "sbin", "interval": "1m"})
    assert r.status_code == 200, r.text
    body = r.json()
    first = body["candles"][0]
    assert first["time"] == int(datetime(2026, 12, 8, 9, 15, tzinfo=IST).timestamp())
    assert (first["open"], first["high"], first["low"], first["close"], first["volume"]) == (800.0, 802.5, 799.0, 801.0, 12000)
    p = smart.calls[0]
    assert p["symboltoken"] == "3045" and p["interval"] == "ONE_MINUTE" and p["exchange"] == "NSE"
    span = datetime.strptime(p["todate"], "%Y-%m-%d %H:%M") - datetime.strptime(p["fromdate"], "%Y-%m-%d %H:%M")
    assert span == timedelta(days=5)


@pytest.mark.asyncio
async def test_index_candles_and_interval_mapping(client, logged_in):
    smart = logged_in()
    r = await client.get("/api/v1/intraday/candles", params={"symbol": "NIFTY 50", "interval": "1H"})
    assert r.status_code == 200
    assert smart.calls[0]["symboltoken"] == "99926000" and smart.calls[0]["interval"] == "ONE_HOUR"


@pytest.mark.asyncio
async def test_candles_cached(client, logged_in):
    smart = logged_in()
    for _ in range(3):
        await client.get("/api/v1/intraday/candles", params={"symbol": "SBIN", "interval": "5m"})
    assert len(smart.calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("params,code", [
    ({"symbol": "NOPE", "interval": "1m"}, 404),
    ({"symbol": "SBIN", "interval": "2m"}, 422),
    ({"symbol": "SBIN", "interval": "1s"}, 422),
])
async def test_candles_errors(client, logged_in, params, code):
    logged_in()
    assert (await client.get("/api/v1/intraday/candles", params=params)).status_code == code


@pytest.mark.asyncio
async def test_angel_error_is_502(client, logged_in):
    logged_in(FakeSmart({"status": False, "message": "Invalid Token", "data": None}))
    r = await client.get("/api/v1/intraday/candles", params={"symbol": "SBIN", "interval": "1m"})
    assert r.status_code == 502 and "Invalid Token" in r.json()["detail"]


@pytest.mark.asyncio
async def test_status(client, monkeypatch):
    for k in ("ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_MPIN", "ANGEL_TOTP_SECRET"):
        monkeypatch.setattr(settings, k, None)
    body = (await client.get("/api/v1/intraday/status")).json()
    assert body["configured"] is False and body["connected"] is False
    assert "1m" in body["intervals"]


# ---- session ---------------------------------------------------------------------

def test_credentials_need_all_four(monkeypatch):
    vals = {"ANGEL_API_KEY": "k", "ANGEL_CLIENT_CODE": "C1", "ANGEL_MPIN": "1234", "ANGEL_TOTP_SECRET": "ABC"}
    for k, v in vals.items():
        monkeypatch.setattr(settings, k, v)
    assert sess.credentials_from_settings() == sess.AngelCredentials("k", "C1", "1234", "ABC")
    monkeypatch.setattr(settings, "ANGEL_MPIN", "  ")
    assert sess.credentials_from_settings() is None


@pytest.mark.parametrize("now,expected_hours", [
    (datetime(2026, 12, 8, 7, 0, tzinfo=IST), 1),
    (datetime(2026, 12, 8, 8, 0, tzinfo=IST), 24),
    (datetime(2026, 12, 8, 15, 30, tzinfo=IST), 16.5),
])
def test_next_relogin(monkeypatch, now, expected_hours):
    monkeypatch.setattr(settings, "ANGEL_RELOGIN_IST", "08:00")
    assert sess.seconds_until_next_relogin(now) == expected_hours * 3600


@pytest.mark.asyncio
async def test_session_login_failure_kept_for_status(monkeypatch):
    async def fail(*a):
        return False
    monkeypatch.setattr(angel_feed, "login", fail)
    s = sess.AngelSession()
    assert await s.login(sess.AngelCredentials("k", "C1", "1234", "ABC")) is False
    assert "rejected" in s.last_error


@pytest.mark.asyncio
async def test_session_login_starts_feed_and_subscribes(monkeypatch):
    calls = []

    async def ok(*a):
        calls.append(("login", a))
        return True

    async def connect():
        calls.append(("connect",))

    async def subscribe(symbols):
        calls.append(("subscribe", symbols))

    monkeypatch.setattr(angel_feed, "login", ok)
    monkeypatch.setattr(angel_feed, "connect", connect)
    monkeypatch.setattr(angel_feed, "subscribe", subscribe)
    s = sess.AngelSession()
    assert await s.login(sess.AngelCredentials("k", "C1", "1234", "ABC"), extra_symbols=["TCS"])
    assert calls[0] == ("login", ("k", "C1", "1234", "ABC"))
    assert calls[1] == ("connect",)
    assert "NIFTY 50" in calls[2][1] and "TCS" in calls[2][1]
    assert s.last_error is None
