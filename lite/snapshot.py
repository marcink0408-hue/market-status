# lite/snapshot.py
# Migawka surowych ramek OHLC do lite/fixtures/<YYYY-MM-DD>/<symbol>_<TF>.csv.
# Port skryptu scripts/snapshot_raw.py z galezi f3-lite, dostosowany do
# lekkiego silnika: zaleznosc od lite/data.py (i wiec yfinance tylko w trybie
# --live), bez analysis/. Zapis wyłącznie do lite/fixtures/ — nigdy do output/.
# Uruchamia uzytkownik lokalnie; skrypt sam nie uruchamia yfinance poza --live.
from __future__ import annotations

import argparse
import sys
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from datetime import datetime, timezone
from pathlib import Path

# yfinance/pandas (nowsze pandas) emituja ostrzezenia stylu Pandas4Warning /
# FutureWarning przy pobieraniu danych — wyciszamy je na poziomie tego skryptu.
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", message=r".*Pandas4.*")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from lite.config import SNAPSHOT_TFS, SYMBOLS  # noqa: E402
from lite.data import TF_MAP_LIVE, fetch_daily_years, load_live  # noqa: E402

FIXTURES_DIR = ROOT / "lite" / "fixtures"
SYMBOL_TIMEOUT_S = 60


def _save_tf(df: pd.DataFrame, path: Path) -> tuple[int, str, str]:
    if df is None or df.empty:
        return 0, "", ""
    df = df.copy()
    if df.index.tzinfo is None:
        df.index = df.index.tz_localize("UTC")
    else:
        df.index = df.index.tz_convert("UTC")
    df.index.name = "datetime_utc"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=True)
    n = len(df)
    first = str(df.index[0])
    last = str(df.index[-1])
    return n, first, last


def _snapshot_one(symbol: str, tf: str, out_dir: Path) -> dict:
    t0 = time.perf_counter()
    row = {
        "symbol": symbol,
        "tf": tf,
        "status": "ERROR",
        "elapsed_s": 0.0,
        "reason": "",
        "candles": 0,
        "first": "",
        "last": "",
    }
    try:
        df = load_live(symbol, tf, live=True)
        if df is None or df.empty:
            row["reason"] = "Brak danych z fetch_ohlc"
            return row
        n, first, last = _save_tf(df, out_dir / f"{symbol}_{tf}.csv")
        row["status"] = "OK"
        row["candles"] = n
        row["first"] = first
        row["last"] = last
    except FuturesTimeout:
        row["reason"] = f"Przekroczono limit {SYMBOL_TIMEOUT_S}s"
    except Exception as e:  # noqa: BLE001
        row["reason"] = f"Blad: {e}"
    row["elapsed_s"] = round(time.perf_counter() - t0, 3)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Swieza migawka surowych ramek OHLC do lite/fixtures/ (tylko --live)."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Pobierz dane na zywo przez lite/data.py (wymaga sieci/yfinance).",
    )
    parser.add_argument(
        "--symbol",
        help="Tylko jeden symbol (np. eurusd).",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Katalog wyjsciowy (domyslnie lite/fixtures/<dzisiejsza data UTC>).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=SYMBOL_TIMEOUT_S,
        help="Limit sekund per symbol/TF.",
    )
    parser.add_argument(
        "--daily-long",
        action="store_true",
        help="Pobierz samo D1 na --years lat do lite/fixtures_long/ (wymaga sieci/yfinance).",
    )
    parser.add_argument(
        "--years",
        type=int,
        default=10,
        help="Liczba lat danych D1 do pobrania przy --daily-long (domyslnie 10).",
    )

    args = parser.parse_args()

    if args.daily_long:
        symbols = [args.symbol] if args.symbol else list(SYMBOLS)
        date_dir = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        out_dir = Path(args.out) if args.out else FIXTURES_DIR.parent / "fixtures_long" / date_dir
        out_dir.mkdir(parents=True, exist_ok=True)

        results: list[dict] = []
        for symbol in symbols:
            row = {
                "symbol": symbol,
                "candles": 0,
                "first": "-",
                "last": "-",
                "status": "ERROR",
                "reason": "",
            }
            try:
                df = fetch_daily_years(symbol, years=args.years)
                if df is None or df.empty:
                    row["reason"] = f"brak danych D1 na {args.years} lat"
                    print(f"{symbol:8} | ERROR | {row['reason']}")
                    results.append(row)
                    continue
                # Odrzuc ewentualnie niezmknieta ostatnia swieczke (dzisiejsza, niepelna).
                last = df.index[-1]
                if last.tzinfo is None:
                    last = last.tz_localize("UTC")
                if last.normalize() >= pd.Timestamp.now(tz="UTC").normalize():
                    df = df.iloc[:-1]
                if df is None or df.empty:
                    row["reason"] = "brak zamknietych swiec D1 po odrzuceniu ostatniej niezmknietej"
                    print(f"{symbol:8} | ERROR | {row['reason']}")
                    results.append(row)
                    continue
                # Zapis tylko poprawnych (pobranych) symboli.
                path = out_dir / f"{symbol}_1D.csv"
                df.index.name = "datetime_utc"
                df.to_csv(path, index=True)
                row.update(
                    {
                        "candles": int(len(df)),
                        "first": str(df.index[0]),
                        "last": str(df.index[-1]),
                        "status": "OK",
                    }
                )
                print(
                    f"{symbol:8} | OK | {len(df)} swiec | {df.index[0]} .. {df.index[-1]} -> {path}"
                )
            except Exception as e:  # noqa: BLE001
                row["reason"] = f"Blad: {e}"
                print(f"{symbol:8} | ERROR | {row['reason']}")
            results.append(row)

        # Podsumowanie na koncu: symbol | liczba swiec | pierwsza | ostatnia | status.
        print("\nPodsumowanie --daily-long:")
        print(f"{'symbol':8} | {'swiec':>6} | {'pierwsza':20} | {'ostatnia':20} | {'status':7}")
        print("-" * 72)
        any_error = False
        for r in results:
            print(
                f"{r['symbol']:8} | {r['candles']:>6} | {r['first']:20} | {r['last']:20} | {r['status']:7}"
            )
            if r["status"] != "OK":
                any_error = True
        # Sumaryczny rozmiar zapisanych plików (tylko symbole OK).
        total_bytes = sum(
            p.stat().st_size for p in out_dir.glob("*_1D.csv") if p.is_file()
        )
        total_kb = total_bytes / 1024
        print(f"\nZapisano do: {out_dir} (tylko symbole ze statusem OK)")
        print(f"Sumaryczny rozmiar plikow: {total_kb:.1f} KB")
        if total_bytes > 10 * 1024 * 1024:
            print(
                f"OSTRZEZENIE: sumaryczny rozmiar przekracza 10 MB "
                f"({total_kb:.1f} KB)"
            )
        sys.exit(1 if any_error else 0)

    if not args.live:
        parser.error(
            "Wymagana jest flaga --live lub --daily-long (brak sieci poza jawnym trybem)."
        )

    symbols = [args.symbol] if args.symbol else list(SYMBOLS)
    date_dir = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_dir = Path(args.out) if args.out else FIXTURES_DIR / date_dir

    ex = ThreadPoolExecutor(max_workers=1)
    try:
        for symbol in symbols:
            for tf in SNAPSHOT_TFS:
                fut = ex.submit(_snapshot_one, symbol, tf, out_dir)
                try:
                    row = fut.result(timeout=args.timeout)
                except FuturesTimeout:
                    row = {
                        "symbol": symbol,
                        "tf": tf,
                        "status": "TIMEOUT",
                        "elapsed_s": float(args.timeout),
                        "reason": f"Przekroczono limit {args.timeout}s",
                        "candles": 0,
                        "first": "",
                        "last": "",
                    }
                print(
                    f"{symbol:8} {tf:3} | {row['status']:7} | {row.get('elapsed_s','?')}s | {row.get('reason','')}"
                )
                if row["status"] == "OK":
                    print(
                        f"    candles={row['candles']} first={row['first']} last={row['last']}"
                    )
    finally:
        ex.shutdown(wait=False)

    print(f"\nZapisano do: {out_dir}")


if __name__ == "__main__":
    main()