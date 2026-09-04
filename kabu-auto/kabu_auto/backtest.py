# -*- coding: utf-8 -*-
"""バックテスト（第6章）: 素直に当てる／総当たり（罠の実演）／walk-forward。

売買のルール: 買いシグナルの日の終値で1株買い、売りシグナルの日の終値で売る。
手数料・スリッページ・税金は入れていない（第7章の話）。
"""
import config
from kabu_auto.strategy import moving_average, find_signals


def run(dates: list, closes: list, short: int, long_: int) -> dict:
    sig = dict(find_signals(dates, moving_average(closes, short), moving_average(closes, long_)))
    realized, entry, entry_d = 0.0, None, None
    equity, trades = [], []
    for i, d in enumerate(dates):
        k = sig.get(d)
        if k == "買い" and entry is None:
            entry, entry_d = closes[i], d
        elif k == "売り" and entry is not None:
            pnl = closes[i] - entry
            realized += pnl
            trades.append((entry_d, entry, d, closes[i], pnl))
            entry = None
        equity.append(realized + ((closes[i] - entry) if entry is not None else 0.0))
    return {"equity": equity, "trades": trades, "total": equity[-1] if equity else 0.0}


def grid_search(dates: list, closes: list, shorts=range(3, 31), longs=range(10, 121, 5)) -> list:
    """[(累積損益, 短期, 長期, 取引回数, 勝率), ...] を良い順に。※やってはいけないことの実演。"""
    out = []
    for s in shorts:
        for l in longs:
            if s >= l or len(closes) < l + 2:
                continue
            r = run(dates, closes, s, l)
            t = r["trades"]
            wr = (sum(1 for x in t if x[4] > 0) / len(t) * 100) if t else 0.0
            out.append((r["total"], s, l, len(t), wr))
    out.sort(reverse=True)
    return out


def walk_forward(dates: list, closes: list, train_days: int = None, test_days: int = None) -> dict:
    """学習期間で総当たり → 決めた期間を、まだ見ていない検証期間で試す → ずらして繰り返す。"""
    train_days = train_days or config.TRAIN_DAYS
    test_days = test_days or config.TEST_DAYS
    wf_dates, wf_equity, windows = [], [], []
    carried, start = 0.0, 0
    while start + train_days + test_days <= len(closes):
        ranked = grid_search(dates[start:start + train_days], closes[start:start + train_days])
        if not ranked:
            break
        _, bs, bl, _, _ = ranked[0]
        warm = max(0, start + train_days - bl - 1)
        seg_d, seg_c = dates[warm:start + train_days + test_days], closes[warm:start + train_days + test_days]
        r = run(seg_d, seg_c, bs, bl)
        cut = (start + train_days) - warm
        base = r["equity"][cut - 1] if cut > 0 else 0.0
        eq = [e - base for e in r["equity"][cut:]]
        wf_dates.extend(dates[start + train_days:start + train_days + test_days])
        wf_equity.extend([carried + e for e in eq])
        carried = wf_equity[-1]
        windows.append((dates[start], dates[start + train_days - 1], dates[start + train_days],
                        dates[start + train_days + test_days - 1], bs, bl, eq[-1]))
        start += test_days
    return {"wf_dates": wf_dates, "wf_equity": wf_equity, "windows": windows}
