# -*- coding: utf-8 -*-
"""kabu-auto の設定（単一の正本）。いじるのは基本ここだけ。

「実発注モードに切り替えて」と頼まれたら、Claude Code は ORDER_MODE を "live" に変える。
それ以外の理由で "live" にしてはいけない（付録A「安全（変更禁止）」）。
"""
from pathlib import Path

# ---- 対象銘柄（第4章のリストから。朝の発注と現在値の確認は kabuステーションAPI なので、登録上限50の内側で 20〜30 まで）
SYMBOLS = [
    "7203",  # トヨタ自動車
    "6758",  # ソニーグループ
    "9984",  # ソフトバンクグループ
    "8306",  # 三菱UFJフィナンシャル・グループ
    "9432",  # NTT
    "6861",  # キーエンス
    "8035",  # 東京エレクトロン
    "9983",  # ファーストリテイリング
    "4063",  # 信越化学工業
    "7974",  # 任天堂
]

# ---- 戦略（第4章の移動平均クロス。第6章の教訓：この数字を「最適化」しない）
SHORT_PERIOD = 5
LONG_PERIOD = 25

# ---- 発注
ORDER_MODE = "paper"        # "paper" = 発注しないモード（既定） / "live" = 実発注
DAILY_ORDER_LIMIT = 3       # 1日に出してよい注文の上限（暴走の被害を抑える）
QTY = 100                   # 1回の株数（単元株。銘柄によって単元が違うので、対象に加える前に確認する）
ACCOUNT_TYPE = 4            # 口座区分: 2=一般 / 4=特定 / 12=法人
ENV = "prod"                # "prod" = 本番(18080) / "test" = 検証(18081)。三点セット（1-5）を揃えること
CONFIRM_WORD = "実弾"        # 実弾モードの合言葉。start.py がこの言葉を打つまで先に進まない。
                            # 変えてよい。"" にすると合言葉なし（おすすめしない。うっかりで本物の注文が飛ぶ）

# ---- 接続
API_BASE = {"prod": "http://localhost:18080/kabusapi", "test": "http://localhost:18081/kabusapi"}[ENV]
EXCHANGE = 1                # 板情報（/board）は東証
ORDER_EXCHANGE = 9          # 注文の市場: 9=SOR。通常時は「1=東証」を指定した現物の新規注文は拒否される（エラー100378）。
                            # 手数料無料化の条件も「SOR選択」（第7章 7-2 ②）。SOR がメンテナンス中のときだけ 1 が使える
REQUEST_INTERVAL = 0.15     # 情報系は 10件/秒 まで → 約 6.7件/秒 に抑える（第3章）
MAX_RETRIES = 3
API_PASSWORD_ENV = "KABU_API_PASSWORD"          # 本番用 APIパスワード（1-4）
API_PASSWORD_ENV_TEST = "KABU_API_PASSWORD_TEST"  # 検証用 APIパスワード（1-4 の「検証用」欄。三点セット・図1-5）

# ---- 日足の入手先（第5章）。日足はすべて J-Quants から取る
#   kabuステーションAPI の時価・板はファイルに残さない（kabuステーション利用規約 第4条「蓄積、編集加工、二次利用」）
#   無料プラン（Free）は 12 週間遅れで、毎晩の判定に要る「今日の分」が取れない。遅れのない有料プランが要る
JQUANTS_API_KEY_ENV = "JQUANTS_API_KEY"   # J-Quants のダッシュボードで発行した API キー
REFRESH_DAYS = 400          # 毎晩、この暦日数ぶんを取り直して置き換える（25日線と、分割の直しを拾うのに足りる長さ）

# ---- 置き場所（このフォルダの中で完結する）
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "daily"      # {code}.csv  Date,Open,High,Low,Close,Volume
STATE_FILE = ROOT / "state" / "account.json"
LOG_DIR = ROOT / "logs"
HOLIDAYS_FILE = ROOT / "data" / "holidays.txt"   # 1行1日 YYYY-MM-DD（土日以外の休場日）

# ---- バックテスト（第6章。窓の長さは結果を見る前に決める）
TRAIN_DAYS = 500
TEST_DAYS = 125

# ---- 手元だけの上書き（config_local.py。.gitignore 済みで配布しない）
#   例: ENV_FILE = r"C:\path\to\.env"  … 環境変数が無いとき、この .env から KABU_API_PASSWORD を読む
ENV_FILE = None
try:
    from config_local import *  # noqa: F401,F403
except ImportError:
    pass
