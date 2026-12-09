import httpx
import pytest
import pytest_asyncio

from app.api.routes import admin_settings as adm
from app.core.config import settings

pytestmark = pytest.mark.asyncio
GOOD = {"Origin": "http://127.0.0.1:8000"}


@pytest.fixture(autouse=True)
def tmp_env(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("SECRET_KEY=abc\nANGEL_API_KEY=\n# KITE_API_KEY=\nLIVE_TRADING_ENABLED=false\n")
    monkeypatch.setattr(adm, "ENV_PATH", env)
    for k in ("ANGEL_API_KEY", "ANGEL_CLIENT_CODE", "ANGEL_MPIN", "ANGEL_TOTP_SECRET", "KITE_API_KEY"):
        monkeypatch.setattr(settings, k, None)
    monkeypatch.setattr(settings, "LIVE_TRADING_ENABLED", False)
    monkeypatch.setattr(settings, "PAPER_CAPITAL", 10000.0)
    return env


@pytest_asyncio.fixture
async def client():
    from app.main import app
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 5000)),
                                 base_url="http://127.0.0.1:8000") as c:
        yield c


async def test_secrets_are_write_only(client, tmp_env):
    r = await client.put("/api/v1/admin/settings", json={"values": {"KITE_API_KEY": "kk_secret_123", "PAPER_CAPITAL": "50000"}}, headers=GOOD)
    assert r.status_code == 200, r.text
    assert "kk_secret_123" not in r.text                      # never echoed back
    f = r.json()["fields"]
    assert f["KITE_API_KEY"]["set"] is True and "value" not in f["KITE_API_KEY"]
    assert f["PAPER_CAPITAL"]["value"] == 50000.0
    text = tmp_env.read_text()
    assert "KITE_API_KEY=kk_secret_123" in text and "# KITE_API_KEY" not in text   # commented line replaced
    assert "SECRET_KEY=abc" in text                           # untouched lines kept
    assert settings.KITE_API_KEY == "kk_secret_123"           # applied without restart
    assert "kk_secret_123" not in (await client.get("/api/v1/admin/settings")).text


async def test_live_trading_needs_confirmation(client):
    r = await client.put("/api/v1/admin/settings", json={"values": {"LIVE_TRADING_ENABLED": "true"}}, headers=GOOD)
    assert r.status_code == 422 and settings.LIVE_TRADING_ENABLED is False
    r = await client.put("/api/v1/admin/settings", json={"values": {"LIVE_TRADING_ENABLED": "true"},
                                                          "confirm_live": adm.LIVE_CONFIRMATION}, headers=GOOD)
    assert r.status_code == 200 and settings.LIVE_TRADING_ENABLED is True
    r = await client.put("/api/v1/admin/settings", json={"values": {"LIVE_TRADING_ENABLED": "false"}}, headers=GOOD)
    assert settings.LIVE_TRADING_ENABLED is False             # turning it off needs no phrase


async def test_rejects_bad_input(client):
    for values in ({"NOT_A_SETTING": "x"}, {"PAPER_CAPITAL": "-5"}, {"EVENT_FILTER": "maybe"},
                   {"ANGEL_API_KEY": "abc\nLIVE_TRADING_ENABLED=true"}):
        r = await client.put("/api/v1/admin/settings", json={"values": values}, headers=GOOD)
        assert r.status_code == 422, values
    assert settings.LIVE_TRADING_ENABLED is False


async def test_only_from_this_computer():
    from app.main import app
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("192.168.1.50", 5000)),
                                 base_url="http://127.0.0.1:8000") as c:
        assert (await c.get("/api/v1/admin/settings")).status_code == 403
        r = await c.put("/api/v1/admin/settings", json={"values": {"KITE_API_KEY": "x"}})
        assert r.status_code == 403


async def test_other_websites_blocked(client):
    r = await client.put("/api/v1/admin/settings", json={"values": {"KITE_API_KEY": "x"}},
                         headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
