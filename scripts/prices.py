"""ウォッチリストの銘柄の日足・1時間足をYahoo Finance（yfinance）から取得して data/prices/ に保存する
（Stooqは2026年からCSV取得にAPIキーが必要になったため使わない）"""
import json, os, datetime as dt
import pandas as pd
import yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "prices")
KEEP = 1500  # 保存する本数（日足・1時間足とも）
# 証券コードでない銘柄（配信ボックスでの呼び名 → Yahoo Finance のティッカー）
ALIAS = {
    "NIYF": "NIY=F",  # CME 日経225先物（円建て）。大阪取引所の先物は Yahoo Finance に無いため代用
}


def load_codes():
    found = []
    path = os.path.join(ROOT, "watchlist.txt")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            c = line.split("#")[0].strip().upper()
            if c:
                found.append(c)
    for c in os.environ.get("IN_CODES", "").replace(",", " ").split():
        found.append(c.strip().upper())
    codes = []
    for c in found:
        if len(c) == 4 and c not in codes:
            codes.append(c)
    return codes


def to_rows(df, intraday):
    if df is None or df.empty:
        return []
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Open", "High", "Low", "Close"])
    idx = df.index
    if intraday:
        if idx.tz is not None:
            idx = idx.tz_convert("Asia/Tokyo")
        ds = idx.strftime("%Y-%m-%d %H:%M")
    else:
        ds = idx.strftime("%Y-%m-%d")
    rows = []
    for d, (o, h, l, c, v) in zip(ds, df.itertuples(index=False)):
        rows.append([d, round(float(o), 2), round(float(h), 2), round(float(l), 2), round(float(c), 2),
                     int(v) if v == v else None])
    return rows[-KEEP:]


def main():
    os.makedirs(OUT, exist_ok=True)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")
    idx_path = os.path.join(OUT, "index.json")
    index = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else {}
    for code in load_codes():
        t = ALIAS.get(code, code + ".T")
        try:
            src = "yahoo"
            d = to_rows(yf.download(t, period="10y", interval="1d", auto_adjust=False, progress=False, threads=False), False)
            h = to_rows(yf.download(t, period="730d", interval="60m", auto_adjust=False, progress=False, threads=False), True)
            if not d:
                raise ValueError("日足が取れませんでした（コードを確認してください）")
            json.dump({"code": code, "updatedAt": now, "d": d, "h": h},
                      open(os.path.join(OUT, code + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            index[code] = {"at": now, "result": "ok", "d": len(d), "h": len(h), "last": d[-1][0], "dsrc": src}
            print(code, "日足", len(d), "本（", src, "）/ 1時間足", len(h), "本")
        except Exception as e:
            index[code] = {"at": now, "result": "error", "msg": str(e)[:200]}
            print(code, "エラー:", e)
    json.dump(index, open(idx_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
