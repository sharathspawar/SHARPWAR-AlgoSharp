import pytest

from app.core.dev_state import dev_state

pytestmark = pytest.mark.asyncio

GOOD = {"Origin": "http://localhost:5173"}
EVIL = {"Origin": "https://evil.example"}


async def test_cross_site_post_refused(client):
    # A plain-text "simple request" skips CORS preflight; the guard must still refuse it.
    r = await client.post("/order/killall", content='{}', headers={**EVIL, "Content-Type": "text/plain"})
    assert r.status_code == 403
    assert dev_state.trading_halted is False
    r = await client.post("/kite/token", json={"api_key": "x", "access_token": "y"}, headers=EVIL)
    assert r.status_code == 403
    assert dev_state.kite_api_key is None


async def test_frontend_origin_and_no_origin_allowed(client, monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "_kite_client", lambda: None)
    assert (await client.post("/order/killall", headers=GOOD)).status_code == 200
    assert (await client.post("/order/resume")).status_code == 200  # curl / agents send no Origin


async def test_cross_site_get_passes_but_cors_hides_it(client):
    r = await client.get("/state", headers=EVIL)
    assert r.status_code == 200
    assert "access-control-allow-origin" not in r.headers
    r = await client.get("/state", headers=GOOD)
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


async def test_halt_blocks_order_and_position_routes(client, monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "_kite_client", lambda: None)
    r = await client.post("/order/killall", headers=GOOD)
    assert r.json()["halted"] is True
    assert (await client.get("/state")).json()["trading_halted"] is True

    r = await client.post("/order/place", json={"symbol": "INFY", "side": "BUY", "qty": 1}, headers=GOOD)
    assert r.status_code == 423
    r = await client.post("/position/open", json=dict(symbol="INFY", qty=1, entry=100, sl=95, target=110), headers=GOOD)
    assert r.status_code == 423

    await client.post("/order/resume", headers=GOOD)
    r = await client.post("/order/place", json={"symbol": "INFY", "side": "BUY", "qty": 1}, headers=GOOD)
    assert r.status_code == 200
