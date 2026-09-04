# -*- coding: utf-8 -*-
"""引け後（平日16時）に回す：今日の終値を貯めて、シグナルを判定し、明日の注文を用意する。

使い方:  py run_collect.py                 今日ぶん（kabuステーションAPIから取得 → 判定）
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
from kabu_auto import api, calendar as cal, data, paper  # noqa: E402


def collect(d: str) -> int:
    """対象銘柄の今日の四本値を kabuステーションAPI から取って CSV に足す。失敗した銘柄数を返す。"""
    try:
        token = api.get_token()
    except api.ApiError as e:
        paper.log(f"[ERROR] {e}")
        return len(config.SYMBOLS)
    failed = 0
    for code in config.SYMBOLS:
        try:
            b = api.board(token, code)
            paper.log(f"  {code} {b.get('SymbolName', '')}: {data.append_today(code, d, b)}")
        except api.ApiError as e:
            failed += 1
            paper.log(f"  {code}: 取得失敗 → {e}")
    try:
        api.unregister_all(token)   # 登録上限50の枠を空けておく（CLAUDE.md）
    except api.ApiError as e:
        paper.log(f"  [WARN] 登録解除に失敗: {e}")
    return failed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=cal.today())
    ap.add_argument("--no-fetch", action="store_true", help="APIから取らず、手元のデータで判定だけ")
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
