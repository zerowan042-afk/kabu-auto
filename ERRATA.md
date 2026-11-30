# 正誤表

『Claude Codeで作る株の自動売買入門』の正誤表です。仕様の変更（証券会社・API・Claude Code）で本文が古くなった箇所も、ここに載せます。

| 日付 | 場所 | 誤 | 正 | 備考 |
|---|---|---|---|---|
| 2026-11-30 | 第5章（5-1・5-3〜5-5）、第7章 7-1c、`kabu-auto/`（`run_collect.py`・`kabu_auto/data.py`） | 「今日」の日足は kabuステーションAPI で取って、自分で CSV に貯める | 日足はすべて J-Quants から取る。kabuステーションAPI で取った時価・板はファイルに残さず、その場で発注の判断に使うだけにする。`run_collect.py` は J-Quants から直近 400 日を取り直す形に変更（`kabu_auto/jquants.py` を追加）。実行は 16:00 から 18:00 へ | 運営の公開回答（kabucom/kabusapi [#1423](https://github.com/kabucom/kabusapi/issues/1423)・[#1424](https://github.com/kabucom/kabusapi/issues/1424) 2026-10-15、[#1466](https://github.com/kabucom/kabusapi/issues/1466) 2026-11-16）で、API・チャートで取ったデータの継続的な保存は kabuステーション利用規約 第4条の「蓄積」にあたり認められない、とされたため。毎晩の判定には J-Quants の遅れのない有料プランが要ります（無料プランは 12 週間遅れ）。旧版のコードで `data/daily/` に貯めた分は、直近 400 日が J-Quants の分で置き換わります。それより古い行に kabuステーションAPI で貯めたものがあれば、消してください |

見つけたら、zerowan042@gmail.com か、このリポジトリの Issues へお知らせください。
