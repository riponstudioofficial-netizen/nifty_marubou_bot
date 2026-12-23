"""NIFTY 1-minute Marubozu scanner with Telegram alerts.

Install once:  pip install yfinance requests
Run:           python nifty_marubozu_bot.py
"""
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
import yfinance as yf

# ---------- SETTINGS ----------
BOT_TOKEN = "9184162439:AAH9On2P0JoR_VrTv4qTHPHbkMmIZwjOaug"   # from BotFather. Keep this file private.
CHAT_ID = ""                          # leave empty: found automatically

# "^NSEI" is the NIFTY 50 index. Add stocks like "RELIANCE.NS", "HDFCBANK.NS"
SYMBOLS = ["^NSEI"]

BODY_RATIO = 0.90        # body must be at least 90% of the candle
MIN_RANGE_PCT = 0.02     # ignore tiny candles (about 5 points on NIFTY at 25,000)
# ------------------------------

IST = ZoneInfo("Asia/Kolkata")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def find_chat_id():
    updates = requests.get(f"{API}/getUpdates", timeout=15).json()
    if not updates.get("ok"):
        raise SystemExit("Telegram rejected the token. Check BOT_TOKEN.")
    for item in reversed(updates["result"]):
        if "message" in item:
            return item["message"]["chat"]["id"]
    raise SystemExit("Send 'hi' to your bot in Telegram, then run this again.")


def send(chat_id, text):
    try:
        reply = requests.post(
            f"{API}/sendMessage",
            data={"chat_id": chat_id, "text": text},
            timeout=15,
        )
        if not reply.ok:
            print("Telegram error:", reply.status_code)
    except requests.RequestException:
        # The error text is not printed because it contains the token
        print("Could not reach Telegram.")


def marubozu(o, h, l, c):
    size = h - l
    if size <= 0 or size / c * 100 < MIN_RANGE_PCT:
        return None
    if abs(c - o) / size < BODY_RATIO:
        return None
    return "BULLISH" if c > o else "BEARISH"


def closed_candles(symbol):
    data = yf.Ticker(symbol).history(period="1d", interval="1m")
    if data.empty:
        return data
    cutoff = datetime.now(IST) - timedelta(minutes=1, seconds=5)
    data = data[data.index <= cutoff]
    return data[data.index.date == datetime.now(IST).date()]


def market_open():
    now = datetime.now(IST)
    return now.weekday() < 5 and "09:15" <= now.strftime("%H:%M") <= "15:32"


def main():
    chat_id = CHAT_ID or find_chat_id()
    send(chat_id, "Marubozu scanner started (1-minute candles).")
    print("Scanner running. Press Ctrl+C to stop.")
    last_seen = {}

    while True:
        if not market_open():
            print("Market closed. Waiting...")
            time.sleep(60)
            continue

        for symbol in SYMBOLS:
            try:
                data = closed_candles(symbol)
                if data.empty:
                    print(symbol, "no data yet")
                    continue
                if symbol in last_seen:
                    new = data[data.index > last_seen[symbol]]
                else:
                    new = data.tail(1)
                for when, row in new.iterrows():
                    o, h, l, c = row[["Open", "High", "Low", "Close"]]
                    signal = marubozu(o, h, l, c)
                    if signal:
                        icon = "🟢" if signal == "BULLISH" else "🔴"
                        name = "NIFTY 50" if symbol == "^NSEI" else symbol
                        send(chat_id,
                             f"{icon} {signal} MARUBOZU\n{name} (1 min)\n"
                             f"Candle: {when:%H:%M} IST\n"
                             f"O {o:.2f}  H {h:.2f}\nL {l:.2f}  C {c:.2f}")
                    last_seen[symbol] = when
                print(datetime.now(IST).strftime("%H:%M:%S"), symbol,
                      "checked up to", data.index[-1].strftime("%H:%M"))
            except Exception as error:
                print(symbol, "error:", error)

        # wake up a few seconds after the next minute starts
        time.sleep(60 - datetime.now(IST).second + 7)


if __name__ == "__main__":
    main()
