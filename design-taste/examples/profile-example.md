---
name: "架空の独立系書店「よみち書房」"
scope: brand
updated: 2026-11-30

axes:
  density: 2
  temperature: 4
  contrast: 3
  geometry: 2
  ornament: 2
  motion: 1
  voice: 2

axes_range:
  density: 1-3
  temperature: 3-5
  contrast: 2-4
  geometry: 1-3
  ornament: 1-3
  motion: 1-2
  voice: 1-3

colors:
  bg: "#FBFAF6"
  surface: "#F1EEE4"
  text: "#24292E"
  muted: "#6A6F73"
  accent: "#2E4A7D"     # 藍。本の帯の色から
  border: "#D9D4C7"
  sale: "#9E3B2F"       # セール表示にだけ使う

fonts:
  display: "Shippori Mincho"
  body: "Zen Kaku Gothic New"
  latin: "EB Garamond"

radius: [0, 2]
spacing: [4, 8, 12, 16, 24, 40, 64, 96]
shadows: none

banned_patterns: ["linear-gradient", "box-shadow: 0", "→", "backdrop-filter"]
---

# Taste Profile: よみち書房

## らしさ

- 3つの形容詞: 静か、行き届いた、少しだけ遊び心
- 人に例えると: 本の話になると急に饒舌になる、物腰の柔らかい店主
- 使う人と場面: 30〜50代の読書好きが、夜に自宅でゆっくり新刊を探す

## Do(理由付き)

- 書影を主役にし、UIは額縁に徹する。店に来る理由は本そのものだから。
- 見出しは明朝、本文はゴシック。紙の本の読み心地と、画面での読みやすさの両立。
- 一覧でも1冊ごとに店主のひとことを添える。チェーン店との違いはここ。

## Don't(理由付き)

- 影・グラデーション・ぼかし。紙の質感と相反する。
- 「今すぐ購入」のような急かす言葉。店の空気に合わない。
- セール色 `sale` をセール以外に使うこと。赤が増えると量販店に見える。

## シグネチャー

各ページに一か所だけ、縦書きの短い一文(店主のひとこと)を置く。

## 書き言葉(voice)

- 文体: ですます。ただし店主のひとことだけは常体
- 句読点: 「、。」
- 避けたい言い回し: 「話題の」「必読」「圧倒的」

## 参照

| 好き / 嫌い | 対象 | 理由 |
|---|---|---|
| 好き | 文庫本の扉ページ | 余白と小さな文字で品よく見せている |
| 嫌い | 大手ECのランキング画面 | 情報が多く、急かされている感じがする |

## 決定ログ

- 2026-11-30 | きっかけ: 「新刊一覧が寂しい」 | 変更: density 1→2、カードに店主のひとことを追加 | 理由: 装飾ではなく言葉で賑やかさを出したい | 範囲: 全体
