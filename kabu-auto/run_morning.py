# -*- coding: utf-8 -*-
"""朝いちばんに押す：接続を確かめて、今日の注文を出す（実発注モードのときだけ）。

使い方:  py run_morning.py            今日
         py run_morning.py --date 2026-09-03

毎朝の手順（第7章 7-3）: ①kabuステーションにログイン → ②このボタン → 「今日は動きます」を見る
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import config                                   # noqa: E402
from kabu_auto import api, calendar as cal, paper  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=cal.today())
    a = ap.parse_args()
    d = a.date
    if config.ORDER_MODE == "live":
        print("★★★ 実発注モードです。この先の注文は本物のお金が動きます ★★★")
        print(f"    1日の上限 {config.DAILY_ORDER_LIMIT} 件 / 1回 {config.QTY} 株 / 口座区分 {config.ACCOUNT_TYPE}")
    try:
        print(api.check_connection())
    except api.ApiError as e:
        print(f"NG: {e}")
        print("今日は動きません。上の原因を直してから、もう一度押してください。")
        return 1
    if not cal.is_trading_day(d):
        print(f"{d} は休場です。今日は注文はありません。")
        return 0
    if config.ORDER_MODE == "live":
        token = api.get_token()
        paper.morning(d, send_func=lambda code, side, qty: api.send_order(token, code, side, qty))
    else:
        paper.morning(d)
    print("今日は動きます。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
