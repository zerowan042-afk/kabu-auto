# -*- coding: utf-8 -*-
"""日足データの置き場（第5章）。

形式: data/daily/{code}.csv   Date,Open,High,Low,Close,Volume（古い順・1日1行）
  過去 … J-Quants や yfinance で取った CSV を import_csv() でこの形に揃えて入れる
  今日 … 引け後に kabuステーションAPI の板情報（OpeningPrice/HighPrice/LowPrice/CurrentPrice/
         TradingVolume）を append_today() で1行足す

CLAUDE.md のとおり、実データのみ。ダミーは作らない。
"""
import csv
from pathlib import Path

import config

COLUMNS = ["Date", "Open", "High", "Low", "Close", "Volume"]

# 入手先ごとの列名の違いを吸収する（左が本書の列名、右が候補）
ALIASES = {
    "Date": ["Date", "date", "日付"],
    "Open": ["Open", "AdjustmentOpen", "AdjO", "O", "open"],
    "High": ["High", "AdjustmentHigh", "AdjH", "H", "high"],
    "Low": ["Low", "AdjustmentLow", "AdjL", "L", "low"],
    "Close": ["Close", "AdjustmentClose", "AdjC", "C", "close", "Adj Close"],
    "Volume": ["Volume", "AdjustmentVolume", "AdjV", "V", "volume"],
}


def path_of(code: str) -> Path:
    return config.DATA_DIR / f"{code}.csv"


def load(code: str) -> list:
    """[{Date, Open, High, Low, Close, Volume}, ...] を古い順で。無ければ []。"""
    p = path_of(code)
    if not p.is_file():
        return []
    rows = []
    with p.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            try:
                rows.append({"Date": r["Date"][:10], "Open": float(r["Open"] or 0), "High": float(r["High"] or 0),
                             "Low": float(r["Low"] or 0), "Close": float(r["Close"]), "Volume": float(r["Volume"] or 0)})
            except (KeyError, ValueError):
                continue
    rows.sort(key=lambda x: x["Date"])
    return rows


def save(code: str, rows: list) -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    seen, out = set(), []
    for r in sorted(rows, key=lambda x: x["Date"]):
        if r["Date"] in seen:
            continue
        seen.add(r["Date"])
        out.append(r)
    tmp = path_of(code).with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in out:
            w.writerow({k: r.get(k, "") for k in COLUMNS})
    tmp.replace(path_of(code))


def closes(code: str, until: str = None) -> tuple:
    """(dates, closes)。until を指定するとその日まで。"""
    rows = [r for r in load(code) if until is None or r["Date"] <= until]
    return [r["Date"] for r in rows], [r["Close"] for r in rows]


def open_of(code: str, date: str):
    """date の寄値。寄値の列が無いデータ（終値だけの CSV）なら終値で代用する。"""
    for r in load(code):
        if r["Date"] == date:
            return r["Open"] or r["Close"] or None
    return None


def append_today(code: str, date: str, board: dict) -> str:
    """板情報（/board の応答）から今日の1行を足す。戻り値は結果の説明（ログ用）。"""
    close = board.get("CurrentPrice")
    if close is None:
        return "値が付いていない（休場・取得時刻が早い?）ので書きません"
    rows = load(code)
    if rows and rows[-1]["Date"] == date:
        return "今日の分はすでにあります（上書きしません）"
    row = {"Date": date, "Open": board.get("OpeningPrice") or 0, "High": board.get("HighPrice") or 0,
           "Low": board.get("LowPrice") or 0, "Close": close, "Volume": board.get("TradingVolume") or 0}
    warn = split_warning(rows, row)
    rows.append(row)
    save(code, rows)
    return f"追記 {date} 終値 {close:,.1f}" + (f"　★{warn}" if warn else "")


def split_warning(rows: list, new_row: dict) -> str:
    """前日比で ±40% を超えたら、暴落ではなく株式分割・併合を疑う（第5章 5-6）。"""
    if not rows:
        return ""
    prev = rows[-1]["Close"]
    if prev and (new_row["Close"] / prev < 0.6 or new_row["Close"] / prev > 1.6):
        return f"前日比 {new_row['Close'] / prev:.2f} 倍。株式分割・併合の可能性。移動平均が誤爆するので確認すること"
    return ""


def import_csv(code: str, src: Path) -> int:
    """J-Quants / yfinance / KABU+ などの CSV を本書の形に揃えて取り込む。戻り値は取り込んだ行数。"""
    with Path(src).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        colmap = {}
        for key, cands in ALIASES.items():
            for c in cands:
                if c in header:
                    colmap[key] = c
                    break
        if "Date" not in colmap or "Close" not in colmap:
            raise ValueError(f"日付と終値の列が見つかりません: {header}")
        rows = load(code)
        have = {r["Date"] for r in rows}
        n = 0
        for r in reader:
            d = (r[colmap["Date"]] or "")[:10].replace("/", "-")
            if len(d) != 10 or d in have:
                continue
            try:
                rows.append({"Date": d,
                             "Open": float(r.get(colmap.get("Open", ""), "") or 0),
                             "High": float(r.get(colmap.get("High", ""), "") or 0),
                             "Low": float(r.get(colmap.get("Low", ""), "") or 0),
                             "Close": float(r[colmap["Close"]]),
                             "Volume": float(r.get(colmap.get("Volume", ""), "") or 0)})
                n += 1
            except ValueError:
                continue
    save(code, rows)
    return n
