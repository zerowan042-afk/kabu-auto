# -*- coding: utf-8 -*-
"""引け後（平日18時）に回す：J-Quants から今日までの日足を取り直し、シグナルを判定し、明日の注文を用意する。

使い方:  py run_collect.py                 今日ぶん（J-Quants から取得 → 判定）
         py run_collect.py --date 2026-09-02 --no-fetch   取得は飛ばして判定だけ（データがある日の再実行）
         py run_collect.py --status

タスクスケジューラ（第5章 5-5）から run_collect.bat 経由で呼ぶ。
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import config                                   # noqa: E402
from kabu_auto import calendar as cal, data, jquants, paper  # noqa: E402


def collect(d: str) -> int:
    """対象銘柄の直近の日足を J-Quants から取り直して CSV を更新する。今日の分が取れなかった銘柄数を返す。

    kabuステーションAPI の時価はここでは使わない（保存してよいのは J-Quants の日足だけ。第5章 5-1）。
    """
    start = cal.days_before(d, config.REFRESH_DAYS)
    failed = 0
    for code in config.SYMBOLS:
        try:
            rows = jquants.daily(code, start, d)
        except jquants.JQuantsError as e:
            failed += 1
            paper.log(f"  {code}: 取得失敗 → {e}")
            continue
        msg = data.refresh(code, d, rows)
        if not rows or rows[-1]["Date"] != d:
            failed += 1
        paper.log(f"  {code}: {msg}")
    return failed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=cal.today())
    ap.add_argument("--no-fetch", action="store_true", help="J-Quants から取らず、手元のデータで判定だけ")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    if a.status:
        print(paper.status())
        return 0
    d = a.date
    if not cal.is_trading_day(d):
        paper.log(f"[skip] {d} は休場です")
        return 0
    if not a.no_fetch:
        failed = collect(d)
        if failed:
            paper.log(f"[WARN] {failed} 銘柄の取得に失敗。黙って止まらないよう、ここに残します（第5章 5-5）")
    paper.evening(d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
