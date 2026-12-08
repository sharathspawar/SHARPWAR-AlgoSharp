> Research report written 8 Dec 2026 from official NSE/SEBI/broker sources (URLs inline). Rules change often: re-check anything you act on. **UNVERIFIED** marks claims not confirmed from a primary source. See [README.md](README.md).

# India/NSE facts for AlgoSharp (agent report, as of 2026-12-08; UNVERIFIED marked)

## Headline changes
- CAS: F&O stocks close via Closing Auction Session 15:30–15:40 from 7 Dec 2026; F&O trades till 15:45; expiring contracts settle on 30-min VWAP.
- NSE MCP disclaimer forbids using its data to "train or fine-tune any AI systems, models, algorithms".

## 1. Costs
Statutory (all brokers):
| Component | MIS | CNC | Futures | Options |
|---|---|---|---|---|
| STT | 0.025% sell | 0.1% buy+sell | 0.05% sell (from 0.02%) | 0.15% premium sell (from 0.1%); 0.15% intrinsic on exercise |
| NSE txn (incl IPFT) | 0.00307%/side | 0.00307% | 0.00183% | 0.03553% premium |
| SEBI | 0.0001% | same | same | same |
| Stamp (buy) | 0.003% | 0.015% | 0.002% | 0.003% |
| GST | 18% of (brokerage+txn+SEBI) |
Sources: STT revision from 1 Apr 2026 (Budget 2026) https://zerodha.com/marketintel/bulletin/445377/revision-in-stt-securities-transaction-tax-from-1st-april-2026 ; https://zerodha.com/charges/ ; NSE txn NSE/FA/73061 eff 1 Mar 2026 https://nsearchives.nseindia.com/content/circulars/FA73061.pdf ; https://www.angelone.in/pricing

Brokers: Zerodha delivery ₹0; intraday/futures min(₹20,0.03%); options ₹20; DP ₹15.34 incl GST; auto square-off ₹50+GST. Angel: delivery & intraday min(₹20,0.1%) floor ₹5 (delivery free ≤₹500 first 30 days); F&O ₹20; DP ₹20+GST.
Formula: brok=f(B)+f(S); stt per segment; txn=r*(B+S); sebi=1e-6*(B+S); stamp=r*B; gst=0.18*(brok+txn+sebi); dp on CNC sell once/scrip/day. Rounding UNVERIFIED. Add slippage separately.
Worked: ₹1L intraday round trip = ₹82.68 (40+25+6.14+0.20+3+8.34) = 0.083% → break-even ~8.3 bps (both brokers). Delivery ₹1L: ~₹237.8 Zerodha, ~₹293.3 Angel.

## 2. Microstructure
- Pre-open (revised from 7 Sep 2026): 09:00–09:05 market+limit; then limit only, random close 09:08–09:10; matching 09:10–09:12. NSE CMTR76187 https://nsearchives.nseindia.com/content/circulars/CMTR76187.pdf ; pre-open also in index/stock futures.
- Continuous 09:15–15:30. CAS (F&O stocks): 15:31–15:36 market+limit within ±3% of ref (VWAP 15:15–15:30); 15:36–15:40 limit only random close 15:38–15:40; auction price = close. Non-F&O close = 30-min VWAP 15:00–15:30. F&O to 15:45 (expiring index contracts stop 15:30). Post-close 15:50–16:00. https://support.zerodha.com/category/trading-and-markets/trading-faqs/general/articles/closing-auction-session ; https://www.angelone.in/knowledge-center/share-market/closing-auction-session-cas-meaning-timings-and-how-it-works . Close-price regime changes 3 Aug 2026 and 7 Dec 2026.
- Tick size (CMTR67133 eff 15 Apr 2025, reviewed periodically): <250: 0.01; 250–1000: 0.05; 1000–5000: 0.10; 5000–10000: 0.50; 10000–20000: 1.00; >20000: 5.00. Index futures 0.05 ≤15k, 0.10 15–30k, 0.20 >30k. https://nsearchives.nseindia.com/content/circulars/CMTR67133.pdf
- Price bands: non-F&O 2/5/10/20% revised by exchange; F&O stocks dynamic ±10% flexing 5%. MWCB on NIFTY/SENSEX 10/15/20% (10% <13:00 45min, 13:00–14:30 15min, after 14:30 none; 15% <13:00 1h45, 13:00–14:00 45min, after 14:00 rest of day; 20% rest of day). https://www.nseindia.com/static/products-services/equity-market-circuit-breakers
- Auto square-off: Zerodha MIS 15:25, F&O 15:26; Angel MIS 15:25 (was 15:10), F&O 15:23, BO 15:10 (re-check). → AlgoSharp SQUARE_OFF_TIME 15:10 is still conservative/ok.
- Settlement T+1; optional T+0 top 500 (coverage UNVERIFIED). Expiries Tuesday from 1 Sep 2025; NIFTY only weekly.
- Index lots (from Dec 2025/Jan 2026): NIFTY 65, BANKNIFTY 30, FINNIFTY 60, MIDCPNIFTY 120, NIFTYNXT50 25. Freeze qty from 1 Dec 2026: NIFTY 1755, BANKNIFTY 600, FINNIFTY 1200, MIDCPNIFTY 2760, NIFTYNXT50 600. Store per date. https://zerodha.com/marketintel/bulletin/464015/quantity-freeze-limits-for-indices-from-december-01-2026
- Bhavcopy is unadjusted; Kite adjusts splits/bonus not dividends. Build own adjustment factors; fills & band checks on raw prices.

## 3. SEBI retail algo framework
- Circular 4 Feb 2025; full framework from 1 Apr 2026 (glide path circular 30 Sep 2025). NSE 20 Nov 2026: static-IP API only for "tech-savvy" clients writing their own algos, with undertaking. https://www.sebi.gov.in/legal/circulars/feb-2025/safer-participation-of-retail-investors-in-algorithmic-trading_91614.html
- Static IP needed for order/GTT endpoints (primary+backup, change ≤1/week); data/WebSocket from any IP. ≤10 orders/sec per exchange-segment needs no strategy registration. Kite: 10/s, 400/min, 5000/day; MARKET/SL-M need market_protection. Angel: placeOrder 9/s, 500/min, 1000/hr; Angel says market & IOC orders prohibited for algo. Daily token expiry. https://support.zerodha.com/category/trading-and-markets/general-kite/kite-api/articles/static-ip ; https://www.angelone.in/news/market-updates/what-s-changing-in-angel-one-s-smartapi-access-from-april-1-2026 ; https://kite.trade/docs/connect/v3/orders/
- IMPACT on AlgoSharp: position_monitor & kill switch use MARKET orders on Kite → must set market_protection (else rejected). Needs static IP for order placement.

## 4. Broker data
- Angel getCandleData max days: 1m 30, 3m 60, 5m/10m 100, 15m/30m 200, 1h 400, 1d 2000. Forum: 500 records cap per response (conflicts — chunk & verify) https://smartapi.angelone.in/smartapi/forum/post/13783 . Rate limit getCandleData 2/s, 40/min, 2000/hr (docs) https://smartapi.angelone.in/docs/RateLimit . WS: 1000 tokens/session, 3 connections/client. Quote REST 50 symbols, 1/s. Terms: personal/internal non-commercial; no redistribution; no explicit ML clause (UNVERIFIED). https://www.angelone.in/terms-and-conditions
- Kite Connect ₹500/mo incl historical; §4(b) forbids building databases/permanent copies without permission → storing training corpus is grey. https://kite.trade/terms

## 5. NSE data licensing
- Website: no automated collection/scraping https://www.nseindia.com/static/nse-terms-of-use . Commercial use needs NDAL licence https://www.nseindia.com/static/market-data/nse-data-policy . Free 2GB research data only for accredited institutions. NSE MCP: no AI training.
- Legal routes: NDAL paid (EOD CM ₹15,000/yr non-members) https://www.nseindia.com/static/market-data/eod-historical-data-subscription ; authorised vendors (UNVERIFIED); broker APIs personal non-redistributed (Angel free; Kite §4(b) risk); manual bhavcopy download (ML use UNVERIFIED).

## 6. Realism checklist
Survivorship (rebuild NIFTY membership from niftyindices press releases; use full bhavcopy universe); gap risk (open from pre-open auction); circuit-locked can't exit; MWCB halts; expiry Tuesday; regime breaks (STT 1 Apr 2026, txn 1 Oct 2024/1 Mar 2026, tick 10 Jun 2024/15 Apr 2025, lots Oct25–Jan26, CAS 3 Aug & 7 Dec 2026, algo rules 1 Apr 2026); special weekend sessions (Budget 1 Feb 2026, Muhurat 8 Nov 2026); holiday calendar from NSE circular FAOP71777 (15 weekday holidays 2026 + 15 Jan 2026 added) https://nsearchives.nseindia.com/content/circulars/FAOP71777.pdf
