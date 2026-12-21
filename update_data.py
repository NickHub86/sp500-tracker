"""Fetch latest S&P 500 daily closes from Twelve Data and update sp500_data.json."""

import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

DATA_FILE = Path("sp500_data.json")
SYMBOL = os.environ.get("TRACKER_SYMBOL", "SPX")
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
    with urllib.request.urlopen(req, timeout=20) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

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
        store = {"symbol": SYMBOL, "name": "S&P 500", "updated": "", "data": []}

    existing = {d: float(c) for d, c in store.get("data", [])}
    before_count = len(existing)

    print(f"Fetching latest daily closes for {SYMBOL} from Twelve Data...")
    new_rows = fetch_daily_closes(SYMBOL, API_KEY, outputsize=30)

    for date_str, close_val in new_rows:
        existing[date_str] = close_val

    merged = sorted([[d, round(c, 2)] for d, c in existing.items()], key=lambda x: x[0])
    added = len(merged) - before_count

    store["symbol"] = SYMBOL
    store["updated"] = merged[-1][0] if merged else ""
    store["data"] = merged

    DATA_FILE.write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
    print(f"Done! Added {added} new trading day(s). Total: {len(merged)}. Latest: {store['updated']} ({merged[-1][1]}).")


if __name__ == "__main__":
    main()