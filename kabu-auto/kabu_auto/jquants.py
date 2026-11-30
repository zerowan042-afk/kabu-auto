# -*- coding: utf-8 -*-
"""J-Quants API（JPX 公式）の窓口（第5章）。日足はすべてここから取る。

- API キーは環境変数 JQUANTS_API_KEY から。値はログに出さない
- 調整済みの四本値（AdjO/AdjH/AdjL/AdjC/AdjVo）を使う。株式分割・併合は過去にさかのぼって直っている
- 無料プラン（Free）は 12 週間遅れ。今日の分が要る毎晩の判定には、遅れのない有料プランが要る（第5章 5-1）
- 429 / 5xx / 接続エラーだけリトライ（1→2→4秒）

kabuステーションAPI で取った時価・板は、ファイルに残さない（kabuステーション利用規約 第4条
「蓄積、編集加工、二次利用」。第5章 5-1）。保存してよい日足はこの J-Quants の分だけ。
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import config

BASE = "https://api.jquants.com/v2/equities/bars/daily"


class JQuantsError(Exception):
    """人が読める日本語の説明つきエラー。"""


def api_key() -> str:
    key = os.environ.get(config.JQUANTS_API_KEY_ENV)
    if not key and getattr(config, "ENV_FILE", None):
        from kabu_auto.api import _read_env_file
        key = _read_env_file(config.ENV_FILE, config.JQUANTS_API_KEY_ENV)
    if not key:
        raise JQuantsError(f"環境変数 {config.JQUANTS_API_KEY_ENV} が設定されていません。"
                           "J-Quants のダッシュボードで API キーを発行し、password_setup.bat と同じやり方で保存して、"
                           "アプリを開き直してください（第5章 5-2）")
    return key


def _get(params: dict) -> dict:
    url = BASE + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"x-api-key": api_key(), "Accept": "application/json"})
    last = None
    for attempt in range(1 + config.MAX_RETRIES):
        if attempt:
            time.sleep(1.0 * 2 ** (attempt - 1))
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:300]
            if e.code == 429 or e.code >= 500:
                last = f"HTTP {e.code} {detail}"
                continue
            hint = {401: "API キーが違うか、期限切れです", 403: "いまのプランでは取れない期間か銘柄です（無料プランは 12 週間より新しい日足が取れません）"}
            raise JQuantsError(f"HTTP {e.code}: {detail} → {hint.get(e.code, 'J-Quants の公式ドキュメントで意味を確認してください')}") from None
        except urllib.error.URLError as e:
            last = str(e)
            continue
    raise JQuantsError(f"J-Quants に繋がらないか、一時的なエラーが続いています（{last}）。しばらく待って再実行してください")


def daily(code: str, date_from: str, date_to: str) -> list:
    """code の日足を [{Date, Open, High, Low, Close, Volume}, ...]（古い順・調整済み）で返す。"""
    params = {"code": code if len(code) == 5 else code + "0", "from": date_from, "to": date_to}
    rows = []
    while True:
        page = _get(params)
        for r in page.get("data") or []:
            close = r.get("AdjC")
            if close is None:          # 売買が成立しなかった日。値を作らない
                continue
            rows.append({"Date": str(r["Date"])[:10],
                         "Open": r.get("AdjO") or close, "High": r.get("AdjH") or close,
                         "Low": r.get("AdjL") or close, "Close": close, "Volume": r.get("AdjVo") or 0})
        key = page.get("pagination_key")
        if not key:
            break
        params["pagination_key"] = key
    rows.sort(key=lambda x: x["Date"])
    return rows
