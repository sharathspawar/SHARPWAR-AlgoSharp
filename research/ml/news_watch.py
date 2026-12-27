"""
Watch NSE's official RSS feeds for announcements about the stocks we hold or might buy.

Source: NSE publishes these feeds for subscribers (https://www.nseindia.com/static/rss-feed).
Each feed only carries the current day, so run this a few times a day (cron) to keep a month of
history. It makes 5 requests per run; please don't run it more than about once an hour.

Items are matched to symbols by the prefix of the attached file's name (e.g. "BANKINDIA6_…")
or by company name, tagged RED / AMBER / GOOD / INFO by keywords, and appended (deduplicated by
link) to data/news/YYYY-MM.jsonl.

Usage:
  python news_watch.py                    # watch: paper holdings + top 30 momentum names
  python news_watch.py --symbols SBIN TCS # watch specific symbols
  python news_watch.py --show 7           # print stored flags for the last 7 days
"""
import argparse
import json
import pathlib
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import requests

HERE = pathlib.Path(__file__).parent
NEWS = HERE / "data" / "news"
LEDGER = HERE / "data" / "paper_longterm.json"
FEEDS = {
    "announcement": "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml",
    "results": "https://nsearchives.nseindia.com/content/RSS/Financial_Results.xml",
    "pledge": "https://nsearchives.nseindia.com/content/RSS/Sast_ReasonForEncumbrance.xml",
    "insider": "https://nsearchives.nseindia.com/content/RSS/InsiderTrading.xml",
    "corporate_action": "https://nsearchives.nseindia.com/content/RSS/Corporate_action.xml",
}
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}

RED = [r"\bsebi\b.*(order|penalt|show cause|adjudicat)", r"show cause", r"\bfraud", r"\bdefault",
       r"auditor.*resign|resign.*auditor", r"insolvency|\bnclt\b|\bibc\b", r"\bsearch\b|\braid\b|survey.*income tax",
       r"downgrad", r"suspension of trading|trading suspended", r"forensic", r"winding up", r"penalty"]
AMBER = [r"litigation|lawsuit|legal proceeding", r"resignation", r"cessation", r"change in auditor", r"credit rating", r"\bgst\b.*(demand|notice)",
         r"tax.*(demand|notice)", r"cyber", r"fire\b|accident|shutdown|strike"]
GOOD = [r"order (win|received|bag)|bagging|receipt of order|award of (contract|order)|letter of award",
        r"upgrad", r"buyback", r"dividend", r"bonus"]


def classify(text: str, feed: str) -> str:
    t = text.lower()
    if feed == "pledge":
        return "RED" if re.search(r"pledge|encumb", t) else "AMBER"
    if any(re.search(p, t) for p in RED):
        return "RED"
    if any(re.search(p, t) for p in AMBER):
        return "AMBER"
    if any(re.search(p, t) for p in GOOD):
        return "GOOD"
    return "INFO"


def symbol_from_link(link: str) -> str:
    base = link.rsplit("/", 1)[-1]
    m = re.match(r"([A-Z&\-]+?)\d*_", base)
    return m.group(1) if m else ""


def watchlist(extra=None) -> dict:
    """symbol -> lowercase company-name fragment (for matching titles)."""
    syms = set(extra or [])
    if LEDGER.exists():
        syms |= set(json.loads(LEDGER.read_text())["holdings"])
    if not extra:
        try:
            from longterm import load
            from rebalance import latest_signal
            close, _, _ = load()
            _, _, _, ranks, _ = latest_signal(close)
            syms |= set(ranks.index[:30])
        except Exception as e:
            print("could not load momentum ranking:", e)
    names = {}
    cache = HERE / "data" / "names.json"
    known = json.loads(cache.read_text()) if cache.exists() else {}
    for s in sorted(syms):
        if s not in known:
            try:
                import yfinance as yf
                known[s] = (yf.Ticker(f"{s}.NS").info.get("longName") or s)
            except Exception:
                known[s] = s
        names[s] = known[s]
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(known, indent=1))
    return names


def norm(name: str) -> str:
    return re.sub(r"\b(limited|ltd|the|india|of)\b|[^a-z0-9 ]", " ", name.lower()).split()


def matches(title: str, link: str, sym: str, name: str) -> bool:
    """Exact matches only: file-name symbol prefix, a 'SYMBOL|…' title, or the FULL company name.
    (A first-word match wrongly tied 'Bosch Home Comfort India' to BOSCHLTD.)"""
    if symbol_from_link(link) == sym.upper():
        return True
    if title.split("|", 1)[0].strip().upper() == sym.upper():
        return True
    t, n = norm(title), norm(name)
    return bool(n) and t == n


def fetch_and_store(names: dict) -> int:
    NEWS.mkdir(parents=True, exist_ok=True)
    stored = 0
    month_file = NEWS / f"{datetime.now():%Y-%m}.jsonl"
    seen = set()
    if month_file.exists():
        seen = {json.loads(l)["link"] for l in month_file.read_text().splitlines() if l.strip()}
    with month_file.open("a", encoding="utf-8") as out:
        for feed, url in FEEDS.items():
            try:
                r = requests.get(url, headers=UA, timeout=30)
                r.raise_for_status()
                items = ET.fromstring(r.content).findall(".//item")
            except Exception as e:
                print(f"{feed}: fetch failed ({e})")
                continue
            for it in items:
                title, link = it.findtext("title") or "", it.findtext("link") or ""
                desc, when = it.findtext("description") or "", it.findtext("pubDate") or ""
                if link in seen:
                    continue
                for sym, name in names.items():
                    if matches(title, link, sym, name):
                        rec = {"symbol": sym, "feed": feed, "time": when, "company": title, "text": desc[:400],
                               "link": link, "flag": classify(f"{title} {desc}", feed)}
                        out.write(json.dumps(rec) + "\n")
                        seen.add(link)
                        stored += 1
                        break
            time.sleep(2)
    return stored


def load_news(days: int) -> list:
    since = datetime.now() - timedelta(days=days)
    out = []
    for f in sorted(NEWS.glob("*.jsonl")):
        for line in f.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            try:
                t = datetime.strptime(rec["time"], "%d-%b-%Y %H:%M:%S")
            except ValueError:
                t = datetime.now()
            if t >= since:
                out.append(rec)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", nargs="*")
    ap.add_argument("--show", type=int)
    a = ap.parse_args()
    if a.show:
        for r in load_news(a.show):
            if r["flag"] != "INFO":
                print(f"{r['flag']:5s} {r['time']} {r['symbol']:12s} [{r['feed']}] {r['text'][:110]}")
        return
    names = watchlist(a.symbols)
    print(f"watching {len(names)} symbols")
    n = fetch_and_store(names)
    print(f"stored {n} new items")
    for r in load_news(1):
        print(f"{r['flag']:5s} {r['time']} {r['symbol']:12s} [{r['feed']}] {r['text'][:110]}")


if __name__ == "__main__":
    main()
