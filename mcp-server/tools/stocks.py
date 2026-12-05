"""How the user's stocks did on their last full trading day: each one's close, and its change from the close before,
from Yahoo Finance's free daily prices. The stocks are STOCKS in profile.env. A tool of the MCP server, brought by the
stocks skill."""
import json
import urllib.error
import urllib.request
from datetime import datetime

from zoneinfo import ZoneInfo

import env_files

CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=10d&interval=1d"
HEADERS = {"User-Agent": "Mozilla/5.0"}  # Yahoo refuses requests without a browser-like one
TIMEOUT = 15  # seconds per stock
MARKET = ZoneInfo("America/New_York")  # the US stock market's time zone, whatever the user's
MARKET_CLOSE = "16:30"  # before this, today's prices aren't a full day yet


def full_days(symbol):
    """[(date, close)] for the stock's full trading days, oldest first, and its name."""
    request = urllib.request.Request(CHART.format(symbol), headers=HEADERS)
    with urllib.request.urlopen(request, timeout=TIMEOUT) as answer:
        result = json.load(answer)["chart"]["result"][0]
    now = datetime.now(MARKET)
    days = []
    for at, close in zip(result.get("timestamp", []), result["indicators"]["quote"][0].get("close", [])):
        day = datetime.fromtimestamp(at, MARKET).date()
        if close is not None and (day < now.date() or now.strftime("%H:%M") >= MARKET_CLOSE):
            days.append((day, close))
    meta = result.get("meta", {})
    return days, meta.get("shortName") or meta.get("longName") or symbol, meta.get("currency", "")


def line(symbol):
    try:
        days, name, currency = full_days(symbol)
    except (urllib.error.URLError, KeyError, IndexError, TypeError, ValueError) as e:
        return f"{symbol}: no prices ({type(e).__name__})"
    if len(days) < 2:
        return f"{symbol}: not enough recent prices"
    (_, before), (day, close) = days[-2], days[-1]
    change = 100 * (close - before) / before
    return f"{symbol} ({name}): closed at {close:,.2f} {currency} on {day:%a %b %-d}, {'up' if change >= 0 else 'down'} {abs(change):.1f}% from {before:,.2f}"


def stocks(args):
    symbols = [s.strip().upper() for s in env_files.profile()["STOCKS"].split(",") if s.strip()]
    return "\n".join(line(s) for s in symbols)


TOOLS = [{"name": "stocks", "run": stocks,
          "description": "How the user's stocks did on their last full trading day: each one's close and its change from "
                         "the close before.",
          "inputSchema": {"type": "object", "properties": {}}}]
