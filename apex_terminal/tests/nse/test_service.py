import pytest

from app.services.nse.client import NseNotFound
from tests.nse.conftest import FakeNse

STOCK = {"updatedAt": "2026-12-08T05:34:27Z", "stock": {
    "symbol": "RELIANCE", "openPrice": 1329.9, "highPrice": 1341.5, "lowPrice": 1328.6,
    "preClosePrice": 1339.0, "lastTradedPrice": 1331.7, "change": -7.7, "perChange": -0.58,
    "volume": 4929901, "fiftyTwoWeekHigh": 1611.8, "fiftyTwoWeekLow": 1152.2,
    "latestTimestamp": "2026-12-08 11:03:27"}}

INDEX = {"index": {"indexName": "NIFTY BANK", "last": 64466.45, "previousClose": 64265.6, "change": 200.85,
                   "percChange": 0.31, "open": 64271.85, "high": 64708.75, "low": 64239.45,
                   "yearHigh": 65193.4, "yearLow": 50000.0, "timeVal": "08-Dec-2026 11:20"}}


def stock_quote(args):
    return STOCK if args["symbol"] == "RELIANCE" else {"error": f"Symbol '{args['symbol']}' not found"}


@pytest.mark.asyncio
async def test_stock_quote_is_normalised(make_service):
    live = FakeNse({"cm_get_stock_quote": stock_quote})
    q = await make_service(live, FakeNse({})).quote(" reliance ")
    assert (q.symbol, q.kind, q.ltp, q.prev_close, q.pct_change, q.volume) == ("RELIANCE", "stock", 1331.7, 1339.0, -0.58, 4929901)
    assert (q.high_52w, q.low_52w) == (1611.8, 1152.2)
    assert q.as_of == "2026-12-08T11:03:27+05:30"
    assert q.delayed is True


@pytest.mark.asyncio
@pytest.mark.parametrize("symbol,index_name", [("BANKNIFTY", "NIFTY BANK"), ("nifty  bank", "NIFTY BANK"), ("NIFTY", "NIFTY 50")])
async def test_index_symbols_route_to_index_quote(make_service, symbol, index_name):
    live = FakeNse({"cm_get_index_quote": lambda a: INDEX})
    q = await make_service(live, FakeNse({})).quote(symbol)
    assert live.calls == [("cm_get_index_quote", {"indexName": index_name})]
    assert q.kind == "index" and q.ltp == 64466.45 and q.as_of == "2026-12-08T11:20:00+05:30"


@pytest.mark.asyncio
async def test_quotes_reports_failures_per_symbol_and_dedupes(make_service):
    live = FakeNse({"cm_get_stock_quote": stock_quote})
    res = await make_service(live, FakeNse({})).quotes(["RELIANCE", "reliance", "NOPE"])
    assert [q.symbol for q in res.quotes] == ["RELIANCE"]
    assert res.errors == {"NOPE": "not found"}
    assert len(live.calls) == 2


@pytest.mark.asyncio
async def test_quotes_rejects_more_than_50(make_service):
    with pytest.raises(ValueError):
        await make_service(FakeNse({}), FakeNse({})).quotes([f"S{i}" for i in range(51)])


def _row(date, close, **extra):
    return {"date": date, "open": close - 1, "high": close + 2, "low": close - 3, "close": close, "volume": 10, **extra}


@pytest.mark.asyncio
async def test_stock_history_walks_back_in_3_month_chunks(make_service):
    chunks = {
        "today": {"data": [_row("2026-11-02", 110), _row("2026-12-07", 120)], "next_end_date": "2026-09-07"},
        "2026-09-07": {"data": [_row("2026-08-03", 100), _row("2026-11-02", 110)], "next_end_date": "2026-06-07"},
        "2026-06-07": {"data": [_row("2026-06-01", 90), {"date": "2026-06-02", "open": 0, "high": 0, "low": 0, "close": 0}],
                       "next_end_date": "2026-03-07"},
    }
    bhav = FakeNse({"get_stock_history": lambda a: chunks[a["endDate"]]})
    h = await make_service(FakeNse({}), bhav).history("RELIANCE", 9)
    assert [c[1]["endDate"] for c in bhav.calls] == ["today", "2026-09-07", "2026-06-07"]
    assert all(c[1]["months"] == 3 for c in bhav.calls)
    # sorted, de-duplicated across chunk overlap, zero rows dropped
    assert [c.time for c in h.candles] == ["2026-06-01", "2026-08-03", "2026-11-02", "2026-12-07"]
    assert h.kind == "stock" and h.adjusted is False and h.interval == "1D"


@pytest.mark.asyncio
async def test_index_history_uses_index_tool_in_12_month_chunks(make_service):
    bhav = FakeNse({"get_index_history": lambda a: {"data": [_row("2026-12-07", 25921.2)], "next_end_date": "2025-12-07"}})
    h = await make_service(FakeNse({}), bhav).history("NIFTY 50", 24)
    assert bhav.calls == [
        ("get_index_history", {"indexName": "NIFTY 50", "months": 12, "endDate": "today"}),
        ("get_index_history", {"indexName": "NIFTY 50", "months": 12, "endDate": "2025-12-07"}),
    ]
    assert h.kind == "index" and len(h.candles) == 1


@pytest.mark.asyncio
async def test_history_without_candles_is_not_found(make_service):
    bhav = FakeNse({"get_index_history": lambda a: {"data": [{"date": "2026-12-07", "close": 6.5}]}})
    with pytest.raises(NseNotFound):
        await make_service(FakeNse({}), bhav).history("NIFTY GS 10YR", 3)


@pytest.mark.asyncio
async def test_indices_filter_keeps_requested_order_and_lists_missing(make_service):
    live = FakeNse({"cm_get_live_indices": lambda a: {"indices": {
        "derivatives": [{"indexName": "NIFTY 50", "last": 26000, "percChange": 0.5, "timeVal": "08-Dec-2026 11:17"},
                        {"indexName": "NIFTY BANK", "last": 64000, "percChange": 0.2}],
        "broad": [{"indexName": "INDIA VIX", "last": 14.45, "percChange": -3.4}],
    }}})
    res = await make_service(live, FakeNse({})).indices(["VIX", "NIFTY 50", "NIFTY XYZ", "BANKNIFTY"])
    assert [v.name for v in res.indices] == ["INDIA VIX", "NIFTY 50", "NIFTY BANK"]
    assert res.missing == ["NIFTY XYZ"]
    assert res.indices[1].group == "derivatives" and res.indices[1].as_of == "2026-12-08T11:17:00+05:30"


@pytest.mark.asyncio
async def test_movers_normalised_and_index_validated(make_service):
    live = FakeNse({"nse_get_market_movers": lambda a: {
        "segment": "NIFTY", "gainersUpdatedAt": "2026-12-08T05:48:17.181450827Z",
        "gainers": [{"symbol": "TITAN", "ltp": 3500, "prev_price": 3400, "perChange": 2.85, "trade_quantity": "7.87 L", "turnover": "275 Cr"}],
        "losers": [{"symbol": "ITC", "ltp": 400, "perChange": -1.5}, {"symbol": "BAD"}]}})
    svc = make_service(live, FakeNse({}))
    m = await svc.movers("nifty", 5)
    assert live.calls == [("nse_get_market_movers", {"indexName": "NIFTY", "limit": 5})]
    assert m.gainers[0].symbol == "TITAN" and m.gainers[0].volume_label == "7.87 L"
    assert [l.symbol for l in m.losers] == ["ITC"]
    assert m.as_of.startswith("2026-12-08T11:18:17")
    with pytest.raises(ValueError):
        await svc.movers("SENSEX", 5)
