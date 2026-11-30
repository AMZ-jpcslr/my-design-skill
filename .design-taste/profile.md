---
name: "my-design-skill リポジトリ"
scope: brand
updated: 2026-11-30

axes:
  density: 2
  temperature: 2
  contrast: 4
  geometry: 1
  ornament: 1
  motion: 1
  voice: 2

axes_range:
  density: 1-3
  temperature: 1-3
  contrast: 3-5
  geometry: 1-2
  ornament: 1-2
  motion: 1-2
  voice: 1-3

colors:
  bg: "#F4F5F7"
  surface: "#FFFFFF"
  text: "#1C1F24"
  muted: "#5B636E"
  accent: "#1E6B58"     # 松葉色。チューニング後の値を示すときだけ使う
  border: "#C9CED6"
  bg_dark: "#15181D"
  surface_dark: "#1D2128"
  text_dark: "#E6E8EB"
  muted_dark: "#9AA2AD"
  accent_dark: "#6FCFAE"
  border_dark: "#3A404A"

fonts:
  display: "IBM Plex Sans JP"
  body: "IBM Plex Sans JP"
  latin: "IBM Plex Sans"

radius: [0, 999]
spacing: [4, 8, 12, 16, 24, 32, 48, 64, 96]
shadows: none

banned_patterns: ["linear-gradient", "radial-gradient", "box-shadow", "→", "backdrop-filter"]
---

# Taste Profile: my-design-skill リポジトリ

README のヒーロー画像を作るときに、Quick Capture の3問を作者の代わりに仮で答えて作ったプロファイル。
作者の確認はまだ取っていない。違うところがあれば直してから使う。

## Quick Capture の仮回答

1. 誰が、どこで: GitHub で README を開いた開発者・デザイナー。ライトとダーク両方のテーマで見る。
2. こうはなってほしくない: 紫グラデーションのSaaSヒーロー、クリーム背景にテラコッタの「AIっぽい上品さ」。
3. 決まっている色・書体: なし。

## らしさ

- 3つの形容詞: 静か、計測的、少しだけ手触り
- 人に例えると: 測定器の目盛りを読み上げてくれる、口数の少ない調律師
- 使う人と場面: スキルを入れるか迷っている人が、READMEを数秒眺めて中身を想像する

## Do(理由付き)

- スキルの中身(7つの軸と、その値を動かすこと)をそのまま図にする。抽象的なビジュアルより、何をするスキルかが一目で分かる。
- 和文は IBM Plex Sans JP、欧文は IBM Plex Sans。温度 低 × 形状 低 の組み合わせ(japanese-typography.md)。
- ライト / ダークの2枚を用意し、README の `<picture>` で切り替える。

## Don't(理由付き)

- グラデーション、影、ぼかし。計測器の静けさと合わない。
- アクセント色を見出しや装飾に使うこと。「あなたの値」を示す専用の色にしておく。
- 英字の飾り見出し、eyebrow ラベル。和文の README なので和文を主役にする。

## シグネチャー

7軸の目盛りの上で、灰色の輪(ありがちな既定値)からアクセント色の点(プロファイルの値)へ線でずらす。
画面の中でアクセント色を使うのはここだけ。

## 書き言葉(voice)

- 文体: 見出しは体言止め・常体、説明はですます
- 句読点: 「、。」
- 避けたい言い回し: 「もっと自由に」「シームレス」「革新的」

## 決定ログ

- 2026-11-30 | きっかけ: README 画像の作成(プロファイルなしで依頼) | 変更: Quick Capture を仮回答で埋めて新規作成 | 理由: 作者が不在のため作業を止めない | 範囲: README 画像
