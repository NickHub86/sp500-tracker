"""Fetch latest daily closes from Twelve Data and update sp500_data.json."""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DATA_FILE = Path("sp500_data.json")
SYMBOL = os.environ.get("TRACKER_SYMBOL", "SPY").strip().upper()
API_KEY = os.environ.get("TWELVE_DATA_API_KEY", "").strip()


def fetch_daily_closes(symbol: str, api_key: str, outputsize: int = 30):
    params = urllib.parse.urlencode({
        "symbol": symbol,
        "interval": "1day",
        "outputsize": outputsize,
        "apikey": api_key,
    })
    url = f"https://api.twelvedata.com/time_series?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "sp500-tracker/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} from Twelve Data: {body}") from e

    if payload.get("status") == "error" or "values" not in payload:
        raise RuntimeError(payload.get("message", f"Unexpected API response: {payload}"))

    closes = []
    for row in payload["values"]:
        date_str = row["datetime"][:10]
        close_val = round(float(row["close"]), 2)
        closes.append((date_str, close_val))
    return closes


def main():
    if not API_KEY:
        print("ERROR: TWELVE_DATA_API_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    if DATA_FILE.exists():
        store = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    else:
        store = {"symbol": SYMBOL, "name": SYMBOL, "updated": "", "data": []}

    # If switching symbols (e.g., SPX -> SPY), pull a clean 500-day history
    switching_symbol = store.get("symbol", "").upper() != SYMBOL
    existing = {} if switching_symbol else {d: float(c) for d, c in store.get("data", [])}
    before_count = len(existing)
    fetch_size = 500 if switching_symbol or not existing else 30

    print(f"Fetching {fetch_size} daily close(s) for {SYMBOL} from Twelve Data...")
    new_rows = fetch_daily_closes(SYMBOL, API_KEY, outputsize=fetch_size)

    for date_str, close_val in new_rows:
        existing[date_str] = close_val

    merged = sorted([[d, round(c, 2)] for d, c in existing.items()], key=lambda x: x[0])
    added = len(merged) - before_count

    store["symbol"] = SYMBOL
    store["name"] = "S&P 500 ETF (SPY)" if SYMBOL == "SPY" else SYMBOL
    store["updated"] = merged[-1][0] if merged else ""
    store["data"] = merged

    DATA_FILE.write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
    print(f"Done! Added {added} day(s). Total: {len(merged)}. Latest: {store['updated']} ({merged[-1][1]}).")


if __name__ == "__main__":
    main()
