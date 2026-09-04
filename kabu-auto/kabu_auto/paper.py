# -*- coding: utf-8 -*-
"""口座の状態と、1日の進め方（第7章）。

  引け後 evening(d) … 1) 前夜の注文を d の寄値で「約定したことにする」（paper）
                      2) d の終値でシグナル判定 → 翌営業日の寄り付きの注文（pending）を作る
                      3) 記録（state/account.json と logs/）
  朝     morning(d)  … 接続確認。ORDER_MODE=="live" のときだけ、d 用の pending を寄成で実発注

state/account.json:
  positions  {code: {qty, entry_date, entry_px}}
  pending    [{code, side, qty, for_date, reason}]
  days       {date: {"filled": [...], "signals": [...], "pnl": 円, "cumulative_pnl": 円}}
  orders     [{date, code, side, qty, mode, result}]   ← 出した（出したつもりの）注文の台帳
"""
import json
from datetime import datetime

import config
from kabu_auto import calendar as cal
from kabu_auto import data, strategy

EMPTY = {"positions": {}, "pending": [], "days": {}, "orders": [], "cumulative_pnl": 0}


def load() -> dict:
    if config.STATE_FILE.is_file():
        return json.loads(config.STATE_FILE.read_text(encoding="utf-8"))
    return json.loads(json.dumps(EMPTY))


def save(st: dict) -> None:
    config.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    st["updated_at"] = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    tmp = config.STATE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(config.STATE_FILE)


def log(msg: str) -> None:
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    with (config.LOG_DIR / "kabu-auto.log").open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}\t{msg}\n")
    print(msg)


# ---------------------------------------------------------------- 引け後

def fill_pending(st: dict, d: str) -> list:
    """d 用の pending を d の寄値で約定したことにする（paper / live 共通の帳簿）。"""
    filled, keep = [], []
    for o in st["pending"]:
        if o["for_date"] != d:
            keep.append(o)
            continue
        px = data.open_of(o["code"], d)
        if not px:
            log(f"  [WARN] {o['code']} の {d} の寄値が無い（休場か、今日の分を取り込む前）。注文を持ち越します")
            keep.append(o)
            continue
        pos = st["positions"].get(o["code"])
        if o["side"] == "買い" and pos is None:
            st["positions"][o["code"]] = {"qty": o["qty"], "entry_date": d, "entry_px": px}
            filled.append({**o, "px": px, "pnl": 0})
        elif o["side"] == "売り" and pos is not None:
            pnl = (px - pos["entry_px"]) * pos["qty"]
            del st["positions"][o["code"]]
            filled.append({**o, "px": px, "pnl": pnl})
        else:
            log(f"  [skip] {o['code']} {o['side']}：建玉の状態と合わないので見送り")
    st["pending"] = keep
    return filled


def make_signals(st: dict, d: str) -> list:
    """d の終値までのデータでシグナルを判定し、翌営業日の寄り付きの注文にする。"""
    nxt = cal.next_trading_day(d)
    out = []
    for code in config.SYMBOLS:
        dates, closes = data.closes(code, until=d)
        if not dates or dates[-1] != d:
            log(f"  [WARN] {code}: {d} の終値が無い（データ収集が失敗?）。判定を飛ばします")
            continue
        sig = strategy.latest_signal(dates, closes)
        held = code in st["positions"]
        if sig == "買い" and not held:
            out.append({"code": code, "side": "買い", "qty": config.QTY, "for_date": nxt, "reason": f"{d} ゴールデンクロス"})
        elif sig == "売り" and held:
            out.append({"code": code, "side": "売り", "qty": st["positions"][code]["qty"], "for_date": nxt, "reason": f"{d} デッドクロス"})
    return out


def evening(d: str) -> dict:
    st = load()
    if d in st["days"]:
        log(f"[skip] {d} は処理済みです（二重に進めません）")
        return st
    log(f"--- {d} 引け後の処理 ---")
    filled = fill_pending(st, d)
    for f in filled:
        log(f"  約定（{config.ORDER_MODE}）: {f['code']} {f['side']} {f['qty']}株 @ {f['px']:,.1f}"
            + (f"  損益 {f['pnl']:+,.0f}円" if f["side"] == "売り" else ""))
    pnl = sum(f["pnl"] for f in filled)
    st["cumulative_pnl"] += pnl
    new = make_signals(st, d)
    st["pending"].extend(new)
    for o in new:
        log(f"  {'出すはずの' if config.ORDER_MODE == 'paper' else '明朝に出す'}注文: {o['for_date']} 寄り付き "
            f"{o['code']} {o['side']} {o['qty']}株（{o['reason']}）")
    if not new:
        log("  新しいシグナルはありません")
    st["days"][d] = {"filled": filled, "signals": new, "pnl": pnl, "cumulative_pnl": st["cumulative_pnl"]}
    save(st)
    log(f"  本日の損益 {pnl:+,.0f}円 / 累積 {st['cumulative_pnl']:+,.0f}円 / 建玉 {len(st['positions'])} 件 / "
        f"明日の注文 {len(new)} 件")
    if config.ORDER_MODE == "live":
        log("  ※実発注モード。実際の約定はkabuステーションの「注文約定照会」で確認してください。ここの損益は寄値による見積もりです")
    return st


# ---------------------------------------------------------------- 朝

def morning(d: str, send_func=None) -> list:
    """d 用の注文を出す。paper なら表示だけ。live なら send_func(code, side, qty) を呼ぶ。"""
    st = load()
    todays = [o for o in st["pending"] if o["for_date"] == d]
    if not todays:
        log(f"[{d}] 今日出す注文はありません")
        return []
    if config.ORDER_MODE != "live":
        for o in todays:
            log(f"[{d}] 出したつもり: {o['code']} {o['side']} {o['qty']}株 寄成（{o['reason']}）")
        return []
    sent_today = sum(1 for x in st["orders"] if x["date"] == d and x["mode"] == "live")
    results = []
    for o in todays:
        if sent_today >= config.DAILY_ORDER_LIMIT:
            log(f"[{d}] 1日の上限（{config.DAILY_ORDER_LIMIT}件）に達したので、これ以上は出しません: {o['code']}")
            break
        try:
            res = send_func(o["code"], o["side"], o["qty"])
            rec = {"date": d, "code": o["code"], "side": o["side"], "qty": o["qty"], "mode": "live",
                   "result": res.get("OrderId", str(res))}
            log(f"[{d}] ★実発注: {o['code']} {o['side']} {o['qty']}株 寄成 → 注文ID {rec['result']}")
            sent_today += 1
        except Exception as e:  # noqa: BLE001
            rec = {"date": d, "code": o["code"], "side": o["side"], "qty": o["qty"], "mode": "live", "result": f"失敗: {e}"}
            log(f"[{d}] 発注失敗: {o['code']} {o['side']} → {e}")
        st["orders"].append(rec)
        results.append(rec)
    save(st)
    return results


def status() -> str:
    st = load()
    lines = [f"モード: {config.ORDER_MODE}　累積損益 {st['cumulative_pnl']:+,.0f}円　建玉 {len(st['positions'])} 件　"
             f"待ち注文 {len(st['pending'])} 件　処理済み {len(st['days'])} 日"]
    for code, p in st["positions"].items():
        lines.append(f"  保有 {code} {p['qty']}株 @ {p['entry_px']:,.1f}（{p['entry_date']}〜）")
    for o in st["pending"]:
        lines.append(f"  注文 {o['for_date']} {o['code']} {o['side']} {o['qty']}株（{o['reason']}）")
    return "\n".join(lines)
