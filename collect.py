"""決算前のアナリスト予想（平均・上限・下限・人数）を Yahoo Finance から保存する。

- 対象：10年保有スクリーナーの公開データ（S&P500）＋ extra.txt の銘柄。
- 次の決算まで DAYS 日以内の銘柄だけを data/<銘柄>.json に足す（決算が終わると Yahoo の予想は次の四半期に切り替わるため）。
- 形：{"2026-12-01": {"earnings_date": "2026-12-02", "eps": {...}, "revenue": {...}, "next_eps": {...}, "next_revenue": {...}}}
  外側の日付は保存した日（米国東部時間）。
"""
import datetime as dt
import json
import sys
import time
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
RANKING_URL = "https://elj3538.github.io/us-long-screener/ranking.json"
DAYS = 10  # 推奨値


def tickers():
    out = []
    try:
        with urllib.request.urlopen(RANKING_URL, timeout=60) as r:
            out = [x.get("yf_symbol") or x["symbol"] for x in json.load(r)["items"]]
    except Exception as e:
        print(f"S&P500 の一覧が取れませんでした：{e}")
    for line in (HERE / "extra.txt").read_text(encoding="utf-8").splitlines():
        t = line.split("#")[0].strip().upper()
        if t:
            out.append(t)
    return sorted({t.replace(".", "-") for t in out})


def row(df, period):
    if df is None or period not in df.index:
        return None
    r = df.loc[period]
    v = {k: r.get(s) for k, s in (("avg", "avg"), ("low", "low"), ("high", "high"), ("n", "numberOfAnalysts"))}
    if any(x is None or x != x for x in v.values()):
        return None
    return {"avg": float(v["avg"]), "low": float(v["low"]), "high": float(v["high"]), "n": int(v["n"])}


def snapshot(symbol, today, ticker_cls):
    t = ticker_cls(symbol)
    ds = [d for d in ((t.calendar or {}).get("Earnings Date") or []) if d >= today]
    if not ds or (min(ds) - today).days > DAYS:
        return None
    e, r = t.earnings_estimate, t.revenue_estimate
    snap = {"earnings_date": min(ds).isoformat(), "eps": row(e, "0q"), "revenue": row(r, "0q"),
            "next_eps": row(e, "+1q"), "next_revenue": row(r, "+1q")}
    return snap if snap["eps"] or snap["revenue"] else None


def main():
    import yfinance as yf
    today = dt.datetime.now(ZoneInfo("America/New_York")).date()
    (HERE / "data").mkdir(exist_ok=True)
    symbols = [a.upper() for a in sys.argv[1:]] or tickers()
    saved = failed = 0
    for s in symbols:
        for attempt in (1, 2):
            try:
                snap = snapshot(s, today, yf.Ticker)
                break
            except Exception as e:
                snap = None
                if attempt == 2:
                    failed += 1
                    print(f"{s}: {type(e).__name__}: {str(e)[:120]}")
                else:
                    time.sleep(5)
        if snap:
            p = HERE / "data" / f"{s}.json"
            old = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
            old[today.isoformat()] = snap
            p.write_text(json.dumps(old, indent=1, sort_keys=True), encoding="utf-8")
            saved += 1
        time.sleep(0.3)
    print(f"対象 {len(symbols)}・保存 {saved}・失敗 {failed}")
    # 半分以上失敗したら赤い印（失敗）にして気づけるようにする
    return 1 if not symbols or failed * 2 > len(symbols) else 0


if __name__ == "__main__":
    sys.exit(main())
