"""Market Status engine - EMA 10/20 cross alerts (D1).

Uses exclusively backend/ema_cross.py. Fetches Yahoo Finance data, detects
EMA 10/20 crosses, updates the dashboard (marketStatus/public +
frontend/data.json) and optionally sends one daily Telegram message after
07:00 Europe/Warsaw with all fresh, not-yet-sent crosses.

Writes to Firebase only under marketStatus/ (public and state_ema1020).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, time
from zoneinfo import ZoneInfo

import requests

from backend.ema_cross import (
    analyze_instrument,
    STATUS_BRAK_DANYCH,
    DIRECTION_LONG,
    DIRECTION_SHORT,
    TREND_WZROSTOWY,
    TREND_SPADKOWY,
)

WARSAW_TZ = ZoneInfo("Europe/Warsaw")
TELEGRAM_MESSAGE_LIMIT = 4096
SEND_HOUR = 7  # Telegram send only at hour >= 07:00 Warsaw

FIREBASE_ROOT = "marketStatus"
PUBLIC_PATH = f"{FIREBASE_ROOT}/public"
STATE_PATH = f"{FIREBASE_ROOT}/state_ema1020"

# (Polish name, Yahoo Finance ticker, category)
INSTRUMENTS = [
    # Indices
    ("US500", "^GSPC", "Indices"),
    ("US30", "^DJI", "Indices"),
    ("NASDAQ", "^IXIC", "Indices"),
    ("US100", "^NDX", "Indices"),
    ("US2000", "^RUT", "Indices"),
    ("UK100", "^FTSE", "Indices"),
    ("DE40", "^GDAXI", "Indices"),
    ("FR40", "^FCHI", "Indices"),
    ("EU50", "^STOXX50E", "Indices"),
    ("JP225", "^N225", "Indices"),
    ("HK50", "^HSI", "Indices"),
    ("ASX200", "^AXJO", "Indices"),
    ("TSX", "^GSPTSE", "Indices"),
    ("KOSPI", "^KS11", "Indices"),
    ("SENSEX", "^BSESN", "Indices"),
    ("NIFTY50", "^NSEI", "Indices"),
    ("IBEX35", "^IBEX", "Indices"),
    ("OMX30", "^OMX", "Indices"),
    ("VIX", "^VIX", "Indices"),
    # Commodities
    ("Z\u0142oto", "GC=F", "Commodities"),
    ("Srebro", "SI=F", "Commodities"),
    ("Mied\u017a", "HG=F", "Commodities"),
    ("Platyna", "PL=F", "Commodities"),
    ("Pallad", "PA=F", "Commodities"),
    ("Ropa WTI", "CL=F", "Commodities"),
    ("Ropa Brent", "BZ=F", "Commodities"),
    ("Gaz ziemny", "NG=F", "Commodities"),
    ("Kukurydza", "ZC=F", "Commodities"),
    ("Pszenica", "ZW=F", "Commodities"),
    ("Soja", "ZS=F", "Commodities"),
    ("\u015aruta sojowa", "ZM=F", "Commodities"),
    ("Olej sojowy", "ZL=F", "Commodities"),
    ("Ry\u017c", "ZR=F", "Commodities"),
    ("Ba\u0142wena", "CT=F", "Commodities"),
    ("Cukier", "SB=F", "Commodities"),
    ("Kawa", "KC=F", "Commodities"),
    ("Kakao", "CC=F", "Commodities"),
    ("Sok pomara\u0144czowy", "OJ=F", "Commodities"),
    ("Trzoda", "HE=F", "Commodities"),
    ("Byd\u0142o", "LE=F", "Commodities"),
    ("Byd\u0142o opasowe", "GF=F", "Commodities"),
    # Currencies (ticker = NAME=X)
    ("EURUSD", "EURUSD=X", "Currencies"),
    ("USDJPY", "USDJPY=X", "Currencies"),
    ("GBPUSD", "GBPUSD=X", "Currencies"),
    ("AUDUSD", "AUDUSD=X", "Currencies"),
    ("NZDUSD", "NZDUSD=X", "Currencies"),
    ("USDCHF", "USDCHF=X", "Currencies"),
    ("USDCAD", "USDCAD=X", "Currencies"),
    ("EURGBP", "EURGBP=X", "Currencies"),
    ("EURJPY", "EURJPY=X", "Currencies"),
    ("GBPJPY", "GBPJPY=X", "Currencies"),
    ("EURCHF", "EURCHF=X", "Currencies"),
    ("EURCAD", "EURCAD=X", "Currencies"),
    ("EURSEK", "EURSEK=X", "Currencies"),
    ("EURHUF", "EURHUF=X", "Currencies"),
    ("USDPLN", "USDPLN=X", "Currencies"),
    ("EURPLN", "EURPLN=X", "Currencies"),
    ("USDMXN", "USDMXN=X", "Currencies"),
    ("USDZAR", "USDZAR=X", "Currencies"),
    ("USDTRY", "USDTRY=X", "Currencies"),
    ("USDCNY", "USDCNY=X", "Currencies"),
    ("USDSGD", "USDSGD=X", "Currencies"),
    ("USDHKD", "USDHKD=X", "Currencies"),
    ("USDINR", "USDINR=X", "Currencies"),
    ("USDTHB", "USDTHB=X", "Currencies"),
    # Crypto
    ("Bitcoin", "BTC-USD", "Crypto"),
]

CATEGORY_ORDER = ["Indices", "Commodities", "Currencies", "Crypto"]
CATEGORY_PL = {
    "Indices": "Indeksy",
    "Commodities": "Surowce",
    "Currencies": "Waluty",
    "Crypto": "Krypto",
}
CATEGORY_EMOJI = {
    "Indices": "\U0001F4CA",
    "Commodities": "\U0001F4E2\uFE0F",
    "Currencies": "\U0001F4B1",
    "Crypto": "\u20BF",
}


def clean_key(symbol: str) -> str:
    """Clean ticker key removing ^ = - . / characters."""
    for ch in "^= -./":
        symbol = symbol.replace(ch, "")
    return symbol


class _FirebaseStub:
    """Firestore stub for local tests (keeps data in memory + file)."""

    def __init__(self, path: str = "data_cache/firebase_stub.json"):
        self._data = {}
        self.path = path
        try:
            with open(path, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except Exception:
            self._data = {}

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2, default=str)
        except Exception:
            pass

    def collection(self, path: str):
        return _StubCollection(self, path)


class _StubCollection:
    def __init__(self, stub, path):
        self.stub = stub
        self.path = path

    def document(self, doc: str):
        return _StubDoc(self.stub, f"{self.path}/{doc}")


class _StubDoc:
    def __init__(self, stub, path):
        self.stub = stub
        self.path = path

    def get(self):
        return _StubSnapshot(self.stub._data.get(self.path))

    def set(self, data, merge: bool = False):
        if merge and self.path in self.stub._data:
            self.stub._data[self.path].update(data)
        else:
            self.stub._data[self.path] = data
        self.stub._save()
        return True


class _StubSnapshot:
    def __init__(self, data):
        self._data = data

    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self):
        return self._data or {}
def _init_firebase():
    """Initialize Firestore or return a stub when no credentials are given."""
    creds_json = os.environ.get("FIREBASE_CREDENTIALS")
    creds_path = os.environ.get("FIREBASE_CREDENTIALS_PATH")
    if not creds_json and not creds_path:
        return _FirebaseStub()
    try:
        import firebase_admin
        from firebase_admin import credentials, firestore

        if not firebase_admin._apps:
            if creds_json:
                cred = credentials.Certificate(json.loads(creds_json))
            else:
                cred = credentials.Certificate(creds_path)
            firebase_admin.initialize_app(cred)
        return firestore.client()
    except Exception:
        return _FirebaseStub()


def _now_warsaw() -> datetime:
    return datetime.now(WARSAW_TZ)


def _iso(dt) -> str:
    if dt is None:
        return None
    if hasattr(dt, "isoformat"):
        return dt.isoformat()
    return str(dt)


def _read_state(db) -> dict:
    """Read state from marketStatus/state_ema1020/<key> -> last sent date.

    Read errors are raised to the caller (exit code 1, no send).
    """
    state = {}
    if isinstance(db, _FirebaseStub):
        prefix = STATE_PATH + "/"
        for path, data in db._data.items():
            if path.startswith(prefix) and isinstance(data, dict):
                key = path[len(prefix):]
                state[key] = data.get("last_sent")
        return state
    for doc in db.collection(STATE_PATH).list_documents():
        snap = doc.get()
        if snap.exists():
            data = snap.to_dict() or {}
            state[doc.id] = data.get("last_sent")
    return state


def _write_public(db, public: dict, frontend_path: str):
    """Write marketStatus/public (replace) and frontend/data.json (dashboard)."""
    db.collection(FIREBASE_ROOT).document("public").set(public)
    try:
        os.makedirs(os.path.dirname(frontend_path), exist_ok=True)
        with open(frontend_path, "w", encoding="utf-8") as f:
            json.dump(public, f, ensure_ascii=False, indent=2, default=str)
    except Exception:
        pass


def _write_state(db, updates: dict):
    """Persist sent cross dates after a successful Telegram send."""
    for key, last_sent in updates.items():
        db.collection(STATE_PATH).document(key).set({"last_sent": last_sent})


def _build_telegram_message(new_crosses: list[dict]) -> str:
    """Build the single Polish Telegram message body."""
    lines = ["\U0001F514 Market Status - nowe przeciecia EMA 10/20 (D1)\n"]
    for category in CATEGORY_ORDER:
        items = [c for c in new_crosses if c["category"] == category]
        if not items:
            continue
        lines.append(CATEGORY_EMOJI[category] + " " + CATEGORY_PL[category])
        for c in items:
            if c["cross"] == DIRECTION_LONG:
                marker = "\U0001F7E2"
                word = "LONG"
                trend_word = TREND_WZROSTOWY
                arrow = "\u25B2"
            else:
                marker = "\U0001F7E4"
                word = "SHORT"
                trend_word = TREND_SPADKOWY
                arrow = "\u25BC"
            day = c["cross_date"].astimezone(WARSAW_TZ).strftime("%d.%m")
            lines.append(
                f"{marker} {c['name']} - przeciecie {word} | trend {trend_word} {arrow} (swieca {day})"
            )
        lines.append("")
    return "\n".join(lines)


def _split_message(text: str, limit: int = TELEGRAM_MESSAGE_LIMIT) -> list[str]:
    """Split a message into parts not longer than limit (split by lines)."""
    if len(text) <= limit:
        return [text]
    parts = []
    current = ""
    for line in text.split("\n"):
        candidate = (current + "\n" + line) if current else line
        if len(candidate) > limit and current:
            parts.append(current)
            current = line
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts


def _send_telegram(token: str, chat_id: str, text: str) -> bool:
    """Send message (possibly split). Returns True on success."""
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for part in _split_message(text):
        try:
            resp = requests.post(
                url,
                data={"chat_id": chat_id, "text": part},
                timeout=20,
            )
            if resp.status_code >= 400:
                return False
        except Exception:
            return False
    return True
def run() -> int:
    """Main entry point of the engine. Returns exit code."""
    now = _now_warsaw()
    db = _init_firebase()

    # 1. Read state (read error = exit code 1, no send).
    try:
        state = _read_state(db)
    except Exception as exc:
        print(f"ERROR reading state from Firebase: {exc}")
        return 1

    # 2. Analyze all instruments.
    results = []
    missing = []
    for name, symbol, category in INSTRUMENTS:
        key = clean_key(symbol)
        try:
            res = analyze_instrument(symbol)
        except Exception:
            res = {"status": STATUS_BRAK_DANYCH}
        entry = {
            "key": key,
            "name": name,
            "symbol": symbol,
            "category": CATEGORY_PL[category],
            "status": res.get("status", STATUS_BRAK_DANYCH),
            "trend": res.get("trend"),
            "cross": res.get("cross"),
            "cross_fresh": res.get("cross_fresh"),
            "cross_date": _iso(res.get("cross_date")),
            "last_candle": _iso(res.get("last_candle")),
            "close": res.get("close"),
        }
        results.append(entry)
        if entry["status"] == STATUS_BRAK_DANYCH:
            missing.append(name)

    # 3. Update dashboard: marketStatus/public + frontend/data.json.
    public = {
        "updated_at": now.isoformat(),
        "source": "Yahoo Finance (1d, 1y)",
        "indicators": "EMA 10 / EMA 20",
        "instruments": results,
    }
    frontend_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "frontend", "data.json")
    )
    _write_public(db, public, frontend_path)

    # 4. Fresh crosses not yet sent.
    new_crosses = []
    for entry in results:
        if (
            entry["status"] != STATUS_BRAK_DANYCH
            and entry["cross_fresh"]
            and entry["cross_date"]
        ):
            key = entry["key"]
            previously = state.get(key)
            if previously != entry["cross_date"]:
                new_crosses.append(entry)

    # 5. Telegram send only after 07:00 Warsaw and only when there are new crosses.
    is_send_time = now.time() >= time(SEND_HOUR, 0)
    sent_updates = {}
    if is_send_time and new_crosses:
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        chat_id = os.environ.get("TELEGRAM_CHAT_ID")
        if token and chat_id:
            message = _build_telegram_message(new_crosses)
            if _send_telegram(token, chat_id, message):
                for entry in new_crosses:
                    sent_updates[entry["key"]] = entry["cross_date"]
                _write_state(db, sent_updates)
            else:
                print("ERROR sending Telegram message.")
        else:
            print("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID missing - skipping send.")
    elif not is_send_time:
        print("Run before 07:00 Warsaw - dashboard update only, no message.")

    # 6. Summary.
    total = len(results)
    print(
        f"Market Status EMA 10/20 (D1) - {total} instruments, "
        f"update at {now:%Y-%m-%d %H:%M %Z}."
    )
    if missing:
        print("NO DATA: " + ", ".join(missing))
    if new_crosses:
        print(
            f"New crosses to send: {len(new_crosses)} (sent: {bool(sent_updates)})."
        )
    else:
        print("No new crosses - no message.")
    return 0


if __name__ == "__main__":
    sys.exit(run())
