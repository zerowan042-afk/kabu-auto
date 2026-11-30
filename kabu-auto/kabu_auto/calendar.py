# -*- coding: utf-8 -*-
"""営業日の判定。土日と、data/holidays.txt に書いた休場日を除く。

休場日の一覧は kabuステーションAPIからは取れない。JPX の公式カレンダー（J-Quants の
取引カレンダーAPI・無料プランで可）から作るか、Claude Code に「今年の東証の休場日を
holidays.txt に書いて」と頼む。年末年始（12/31〜1/3）は書かなくても休みとして扱う。
"""
import datetime as _dt
from functools import lru_cache

import config


@lru_cache(maxsize=1)
def holidays() -> set:
    days = set()
    if config.HOLIDAYS_FILE.is_file():
        for line in config.HOLIDAYS_FILE.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if len(s) >= 10 and s[0] != "#":
                days.add(s[:10])
    return days


def to_date(s: str) -> _dt.date:
    return _dt.date(int(s[0:4]), int(s[5:7]), int(s[8:10]))


def is_trading_day(s: str) -> bool:
    d = to_date(s)
    if d.weekday() >= 5:
        return False
    if (d.month == 12 and d.day == 31) or (d.month == 1 and d.day <= 3):
        return False
    return s not in holidays()


def next_trading_day(s: str) -> str:
    d = to_date(s) + _dt.timedelta(days=1)
    while not is_trading_day(f"{d:%Y-%m-%d}"):
        d += _dt.timedelta(days=1)
    return f"{d:%Y-%m-%d}"


def today() -> str:
    return f"{_dt.date.today():%Y-%m-%d}"


def days_before(s: str, n: int) -> str:
    """s の n 暦日前（YYYY-MM-DD）。J-Quants から取り直す期間の始まりに使う。"""
    return f"{to_date(s) - _dt.timedelta(days=n):%Y-%m-%d}"
