import time
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import config


def _retry(fn, retries=3, backoff=2):
    """Lesson: Kite API drops mid-session — retry before propagating the error."""
    for attempt in range(retries):
        try:
            return fn()
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep(backoff * (attempt + 1))

def get_historical_kite(kite, symbol, interval="day", days=90):
    """Fetch historical OHLCV from Kite Connect."""
    to_date = datetime.now()
    from_date = to_date - timedelta(days=days)
    instruments = f"{config.EXCHANGE}:{symbol}"
    data = kite.historical_data(
        kite.ltp(instruments)[instruments]["instrument_token"],
        from_date, to_date, interval
    )
    df = pd.DataFrame(data)
    df.set_index("date", inplace=True)
    return df


def get_historical_yfinance(symbol, interval="1d", period="3mo"):
    """Fetch historical OHLCV from yfinance (free fallback)."""
    ticker = yf.Ticker(f"{symbol}.NS")
    df = ticker.history(period=period, interval=interval)
    df.rename(columns={
        "Open": "open", "High": "high", "Low": "low",
        "Close": "close", "Volume": "volume"
    }, inplace=True)
    return df[["open", "high", "low", "close", "volume"]]


def get_nifty_historical(period="3mo"):
    """Fetch NIFTY50 daily data from yfinance — used for live beta computation."""
    df = yf.Ticker("^NSEI").history(period=period, interval="1d")
    df.rename(columns={
        "Open": "open", "High": "high", "Low": "low",
        "Close": "close", "Volume": "volume"
    }, inplace=True)
    return df[["open", "high", "low", "close", "volume"]]


def get_ltp(kite, symbols):
    """Get latest traded price for list of symbols."""
    instruments = [f"{config.EXCHANGE}:{s}" for s in symbols]
    ltp_data = _retry(lambda: kite.ltp(instruments))
    return {
        s: ltp_data[f"{config.EXCHANGE}:{s}"]["last_price"]
        for s in symbols
    }


def get_quotes(kite, symbols):
    """Get full quote including OHLC, volume, buy/sell qty."""
    instruments = [f"{config.EXCHANGE}:{s}" for s in symbols]
    return _retry(lambda: kite.quote(instruments))


def get_intraday(kite, symbol, interval="5minute"):
    """Get today's intraday candles."""
    today = datetime.now().date()
    instruments = f"{config.EXCHANGE}:{symbol}"
    token = _retry(lambda: kite.ltp(instruments)[instruments]["instrument_token"])
    data = _retry(lambda: kite.historical_data(
        token,
        datetime.combine(today, datetime.min.time()),
        datetime.now(),
        interval
    ))
    df = pd.DataFrame(data)
    if not df.empty:
        df.set_index("date", inplace=True)
    return df
