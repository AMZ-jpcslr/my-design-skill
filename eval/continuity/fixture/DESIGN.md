---
version: alpha
name: はぐるま舎
description: 手仕事、静か、機械の温かみ
colors:
  background: "#F7F4EC"
  surface: "#EFEADF"
  on-surface: "#2B2A26"
  on-surface-variant: "#6B675E"
  primary: "#B5532A"
  outline: "#DDD6C7"
  white: "#FFFFFF"
  error: "#A33A1E"
typography:
  headline-display:
    fontFamily: Zen Old Mincho
    fontSize: "41px"
    lineHeight: 1.4
  headline-md:
    fontFamily: Zen Old Mincho
    fontSize: "26px"
    lineHeight: 1.5
  body-md:
    fontFamily: Zen Kaku Gothic New
    fontSize: "17px"
    lineHeight: 1.8
  label-md:
    fontFamily: Zen Kaku Gothic New
    fontSize: "15px"
    lineHeight: 1.5
rounded:
  none: "0px"
  sm: "4px"
spacing:
  xs: "8px"
  sm: "16px"
  md: "24px"
  lg: "40px"
  xl: "64px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.background}"
    typography: "{typography.label-md}"
    rounded: "{rounded.sm}"
    padding: "{spacing.sm}"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.on-surface}"
    typography: "{typography.body-md}"
    rounded: "{rounded.sm}"
    padding: "{spacing.lg}"
---

# はぐるま舎

<!-- design-taste {"source": "design-taste", "scope": "brand", "updated": "2026-11-30", "axes": {"density": 2, "temperature": 4, "contrast": 3, "geometry": 2, "ornament": 2, "motion": 1, "voice": 3}, "axes_range": {"density": "1-3", "temperature": "3-5", "contrast": "2-4", "geometry": "1-3", "ornament": "1-4", "motion": "1-2", "voice": "2-4"}, "fonts": {"display": "Zen Old Mincho", "body": "Zen Kaku Gothic New"}, "color_roles": {"bg": "background", "surface": "surface", "text": "on-surface", "muted": "on-surface-variant", "accent": "primary", "border": "outline", "white": "white", "error": "error"}, "color_notes": {"accent": "真鍮が酸化した銅色"}, "radius": [0, 4], "spacing": [8, 16, 24, 40, 64], "fallback_fonts": [], "shadows": "none", "banned_patterns": ["linear-gradient", "box-shadow"], "screens": {}} -->

## Overview

テイスト軸(1〜5、design-taste の定義): density 2、temperature 4、contrast 3、geometry 2、ornament 2、motion 1、voice 3

### らしさ

- 3つの形容詞: 手仕事、静か、機械の温かみ
- 人に例えると: 無口だが説明を頼むと丁寧に教えてくれる職人
- 使う人と場面: 受注制作を検討している大人。スマホで作品を眺め、PCで問い合わせる

### シグネチャー

ヒーローの右上にある、線画の歯車。

### 書き言葉(voice)

- 文体: ですます。くだけすぎず、事務的すぎない
- 句読点: 「、。」
- 避けたい言い回し: 「〜させていただきます」の連続、「革新的」「こだわりの」

## Colors

- **background** `#F7F4EC`
- **surface** `#EFEADF`
- **on-surface** `#2B2A26`
- **on-surface-variant** `#6B675E`
- **primary** `#B5532A` … 真鍮が酸化した銅色
- **outline** `#DDD6C7`
- **white** `#FFFFFF`
- **error** `#A33A1E`

## Typography

- display: Zen Old Mincho
- body: Zen Kaku Gothic New

fontSize / lineHeight はテイスト軸(密度・コントラスト)から導いた目安です。和文の本文は行間 1.7〜2.0 を基本にします。

## Layout

余白スケール: 8px, 16px, 24px, 40px, 64px(密度 2)

## Elevation & Depth

影: none

## Shapes

角丸: 0px, 4px(形状 2)

## Components

button-primary と card は、トークンの使い方を示す最小の例です。

## Do's and Don'ts

### Do

- 作品写真と余白を主役にする(作品そのものが一番の説明になるため)
- 歯車のモチーフは線画で、薄く一か所だけ(機械らしさを静かに伝えるため)

### Don't

- グラデーションや影(工業製品の広告のように見えるため)
- 絵文字、英字の飾り見出し(手仕事の落ち着きと合わないため)
- `linear-gradient` を使わない(機械チェック対象)
- `box-shadow` を使わない(機械チェック対象)
