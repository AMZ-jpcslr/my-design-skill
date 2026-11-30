# 和文組版と日本語UIの注意

## 書体

- 和文フォントは必ず明示する。OS 既定任せにしない。
- Web で使いやすい選択肢(Google Fonts で配信あり): Noto Sans JP / Noto Serif JP / BIZ UDPGothic / BIZ UDPMincho / Zen Kaku Gothic New / Zen Maru Gothic / Zen Old Mincho / M PLUS 1p / M PLUS Rounded 1c / Shippori Mincho / IBM Plex Sans JP / Murecho / Kosugi Maru
- 温度・形状の軸との対応の目安:
  - 温度 低 × 形状 低: IBM Plex Sans JP、Noto Sans JP(細め)
  - 温度 中: Zen Kaku Gothic New、BIZ UDPGothic(可読性重視)
  - 温度 高 × 形状 高: Zen Maru Gothic、M PLUS Rounded 1c
  - 格調・伝統: Shippori Mincho、Zen Old Mincho、Noto Serif JP
- 欧文を和文と組み合わせるときは、欧文を先に書いて和文をフォールバックにする: `font-family: "Inter", "Zen Kaku Gothic New", sans-serif;`。欧文書体は和文の骨格(ゴシック↔明朝)と揃えるのが基本。
- Windows で游ゴシックを使う場合は `font-weight: 500` 以上にする(400は細く見える)。
- 和文Webフォントは重いので、使うウェイトは2つまでに絞り、`display=swap` を付ける。

## 行間・字間・行長

- 本文 `line-height`: ゴシック 1.7〜1.9、明朝 1.8〜2.0。見出しは 1.3〜1.5。
- 本文 `letter-spacing`: 0〜0.05em。見出しを詰めたいときは `font-feature-settings: "palt"` を使う(本文には基本使わない)。
- 1行の文字数: 本文は全角 25〜40字。`max-width: 36em` 前後。
- 全大文字・字間を広げたラベルは和文では機能しない。和文の小見出しはウェイトとサイズで差をつける。

## 約物・禁則

- `line-break: strict;` と `word-break: normal;` を基本に。日本語の文中で `word-break: break-all` は使わない。
- 見出しの改行位置を制御したいときは `word-break: auto-phrase;`(対応ブラウザ)か、文節で `<wbr>` を入れる。
- 句読点はプロファイルで統一(「、。」か「,.」か)。混在させない。
- 括弧の連続で間延びするときは `font-feature-settings: "palt"` か `text-spacing-trim`(対応ブラウザ)。

## 日本語UIのコピー

- 英字の飾り見出し(ABOUT / SERVICE)は、ブランドが望む場合だけ使う。使うなら和文の方を主役にする。
- 語尾をプロファイルの `voice` に合わせて統一する(ですます / である / 体言止め)。同じ語尾を3回以上続けない。
- ボタンは「〜する」の動詞で、何が起きるかを書く(「送信」より「見積もりを依頼する」)。
- 敬語の過剰(「〜させていただきます」の連続)は事務的・固い印象になる。voice 1〜2 でも1文に1つまで。
