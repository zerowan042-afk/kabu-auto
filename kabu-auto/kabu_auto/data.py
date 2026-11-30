# -*- coding: utf-8 -*-
"""日足データの置き場（第5章）。

形式: data/daily/{code}.csv   Date,Open,High,Low,Close,Volume（古い順・1日1行）
  中身 … J-Quants の調整済み日足（kabu_auto/jquants.py）。毎晩 refresh() で取り直して丸ごと置き換える
         （分割・併合で過去の値が直るので、足すより置き換えるほうが正しい）
  ほか … yfinance などで取った CSV を import_csv() でこの形に揃えて入れることもできる

kabuステーションAPI で取った時価・板はここに書かない（kabuステーション利用規約 第4条。第5章 5-1）。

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
    "Volume": ["Volume", "AdjustmentVolume", "AdjVo", "AdjV", "Vo", "V", "volume"],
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


def refresh(code: str, date: str, fetched: list) -> str:
    """J-Quants から取り直した直近の日足（jquants.daily の戻り値）で、その期間を置き換える。
    期間の外の行は残す。戻り値は結果の説明（ログ用）。"""
    if not fetched:
        return "J-Quants から1行も取れませんでした。手元のデータはそのままにします"
    old = load(code)
    start = fetched[0]["Date"]
    end = fetched[-1]["Date"]
    rows = [r for r in old if r["Date"] < start] + fetched + [r for r in old if r["Date"] > end]
    note = ""
    same = {r["Date"]: r["Close"] for r in old if start <= r["Date"] <= end}
    for r in fetched:
        prev = same.get(r["Date"])
        if prev and abs(r["Close"] / prev - 1) > 0.01:
            note = (f"　★{r['Date']} の終値が前回と違います（{prev:,.1f} → {r['Close']:,.1f}）。"
                    f"分割・併合で過去の値が直った可能性。{start} より古い行も取り直してください")
            break
    save(code, rows)
    last = fetched[-1]
    if last["Date"] != date:
        return (f"{date} の分はまだ J-Quants に載っていません（最新 {last['Date']}）。"
                "時刻を遅らせて取り直すか、プランの遅れを確認してください" + note)
    return f"{date} 終値 {last['Close']:,.1f}" + note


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
