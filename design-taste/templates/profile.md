---
# ── 機械が読む部分(scripts/check_profile.py が使う) ──
name: ""                # このプロジェクトのプロファイル名(例: Acme コーポレートサイト / README のヒーロー画像)
scope: brand            # brand(ブランドの規定に従う)| personal(作り手の好みで決めてよい)。どちらでもこのプロジェクト専用
updated: 2026-01-01

axes:                   # 1〜5。3が中庸。定義は references/taste-axes.md
  density: 3
  temperature: 3
  contrast: 3
  geometry: 3
  ornament: 3
  motion: 3
  voice: 3

axes_range:             # 許容範囲。ここを外れる提案はしない
  density: 1-5
  temperature: 1-5
  contrast: 1-5
  geometry: 1-5
  ornament: 1-5
  motion: 1-5
  voice: 1-5

colors:                 # 役割: 値。役割名は自由に追加してよい
  bg: ""
  surface: ""
  text: ""
  muted: ""
  accent: ""
  border: ""

fonts:
  display: ""
  body: ""
  latin: ""

fallback_fonts: []      # 書体スタックの2番目以降に置いてよい追加の書体。例: ["BIZ UDPGothic"]
                        # ヒラギノ・游・メイリオ・Segoe UI などの OS 標準書体は書かなくても許可される

radius: []              # 使ってよい角丸(px)。例: [0, 4, 999]
spacing: []             # 余白スケール(px)。例: [4, 8, 12, 16, 24, 32, 48]
shadows: ""             # none / subtle / 自由記述

banned_patterns: []     # 出てきたら違反にする文字列や CSS。例: ["linear-gradient", "→"]

screens: {}             # 画面ごとの使い分け。全体ルールの上で、その画面だけ変える所。例:
#  works:
#    match: ["works/*.html"]        # このプロファイルのフォルダからの相対パス(glob)
#    axes: {ornament: 4}            # axes_range の中で
#    allow_patterns: ["<svg"]       # この画面だけ禁止を解く
#  contact:
#    match: ["contact.html"]
#    axes: {ornament: 1, voice: 2}  # 読みやすさと丁寧さを優先
#    colors: {error: "#B3261E"}     # この画面だけ足す色
---

# Taste Profile: (名前)

## らしさ

- 3つの形容詞:
- 人に例えると:
- 使う人と場面:

## Do(理由付き)

- 

## Don't(理由付き)

- 

## シグネチャー

一か所だけ大胆にするなら、ここ:

## 画面ごとの使い分け

全体のらしさは保ったまま、画面の目的に合わせて変える所。上の `screens` と対応させ、理由を書く。

| 画面 | 変える所 | 理由 |
|---|---|---|
|  |  |  |

## 書き言葉(voice)

- 文体: ですます / である / くだけた
- 句読点: 「、。」/「,.」
- 避けたい言い回し:

## 参照

| 好き / 嫌い | 対象(URL・作品) | 理由 |
|---|---|---|
|  |  |  |

## 決定ログ

<!-- ユーザーが「次からもこれで」と選んだものだけを追記する。形式:
- YYYY-MM-DD | きっかけ: 「…」 | 変更: … | 理由: … | 保存先: 全体 / 画面: <名前>
「今回だけ」の変更はここに書かない。
-->
