"""ウォッチリストの銘柄の日足（Stooq、取れなければYahoo）・1時間足（Yahoo）を取得して data/prices/ に保存する"""
import json, os, datetime as dt
import pandas as pd
import yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "prices")
KEEP = 1500  # 保存する本数（日足・1時間足とも）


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


def stooq_daily(code):
    """日足をStooqのCSVから取る（取れなければ None）"""
    import io, requests
    url = f"https://stooq.com/q/d/l/?s={code.lower()}.jp&i=d"
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    text = r.text.strip()
    if not text.lower().startswith("date"):
        raise ValueError("StooqのCSVではない応答: " + text[:80].replace("\n", " "))
    df = pd.read_csv(io.StringIO(text))
    df = df.rename(columns=str.title).dropna(subset=["Open", "High", "Low", "Close"])
    rows = []
    for d, o, h, l, c, v in zip(df["Date"], df["Open"], df["High"], df["Low"], df["Close"],
                                df["Volume"] if "Volume" in df else [None] * len(df)):
        rows.append([str(d)[:10], round(float(o), 2), round(float(h), 2), round(float(l), 2), round(float(c), 2),
                     int(v) if v == v and v is not None else None])
    return rows[-KEEP:]


def main():
    os.makedirs(OUT, exist_ok=True)
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")
    idx_path = os.path.join(OUT, "index.json")
    index = json.load(open(idx_path, encoding="utf-8")) if os.path.exists(idx_path) else {}
    for code in load_codes():
        t = code + ".T"
        try:
            src = "stooq"
            try:
                d = stooq_daily(code)
            except Exception as e:
                print(code, "Stooqで取れず、Yahooを使用:", e)
                d, src = [], "yahoo"
            if not d:
                d = to_rows(yf.download(t, period="10y", interval="1d", auto_adjust=False, progress=False, threads=False), False)
                src = "yahoo"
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
