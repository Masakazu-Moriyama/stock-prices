"""テスト用：先物・指数・ETFの銘柄コードが Yahoo Finance（yfinance）で取れるかを確かめ、
data/probe/futures.json に本数・期間・最新値だけを書く。株価データ本体は保存しない。
ウォッチリストや prices.py には触れない。"""
import json, os, datetime as dt
import pandas as pd
import yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "probe")
TICKERS = {
    "NIY=F": "CME 日経225先物（円建て）",
    "NKD=F": "CME 日経225先物（ドル建て）",
    "^N225": "日経平均株価（指数）",
    "^TOPX": "TOPIX（指数）",
    "998405.T": "TOPIX（指数・別コード）",
    "1321.T": "日経225連動ETF",
    "1306.T": "TOPIX連動ETF",
}


def info(df, intraday):
    if df is None or df.empty:
        return {"n": 0}
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    df = df.dropna(subset=["Close"])
    if df.empty:
        return {"n": 0}
    idx = df.index
    if intraday and idx.tz is not None:
        idx = idx.tz_convert("Asia/Tokyo")
    fmt = "%Y-%m-%d %H:%M" if intraday else "%Y-%m-%d"
    return {"n": int(len(df)), "first": idx[0].strftime(fmt), "last": idx[-1].strftime(fmt),
            "lastClose": round(float(df["Close"].iloc[-1]), 2)}


def main():
    os.makedirs(OUT, exist_ok=True)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")
    res = {}
    for t, name in TICKERS.items():
        r = {"name": name}
        try:
            r["d"] = info(yf.download(t, period="10y", interval="1d", auto_adjust=False, progress=False, threads=False), False)
            r["h"] = info(yf.download(t, period="730d", interval="60m", auto_adjust=False, progress=False, threads=False), True)
        except Exception as e:
            r["error"] = str(e)[:200]
        res[t] = r
        print(t, r)
    json.dump({"at": now, "results": res}, open(os.path.join(OUT, "futures.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
