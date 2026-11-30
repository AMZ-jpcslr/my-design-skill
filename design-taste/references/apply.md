# Apply: プロファイルを適用して作る

## 1. プロファイル → 今回のトークン

プロファイルの `tokens` をそのまま CSS 変数にする。足りないものは軸の値から導く。

```css
:root {
  /* color: プロファイルの role 名をそのまま変数名に */
  --color-bg: …;  --color-surface: …;  --color-text: …;
  --color-muted: …;  --color-accent: …;  --color-border: …;
  /* type */
  --font-display: …;  --font-body: …;
  /* shape / space */
  --radius-s: …;  --radius-m: …;
  --space-1: …; /* spacing scale を順に */
}
```

軸からの導出の目安(プロファイルにトークンがないとき):

| 軸 | 1 | 3 | 5 |
|---|---|---|---|
| density → 基本余白 / 本文サイズ | 32px〜 / 17–18px | 16–24px / 16px | 8–12px / 14px |
| contrast → 見出し:本文 サイズ比 | 1.6倍 | 2.4倍 | 4倍以上 |
| geometry → 角丸 | 0–2px | 6–8px | 16px〜 / pill |
| ornament → 装飾要素の数 | 0 | 1種類 | 2種類まで |
| motion → アニメーション | 操作への応答のみ、≤150ms | 応答 + 1つの演出 | 演出を複数(reduced-motion で全停止) |

**プロファイル外の値を足すときは、理由を設計メモに書く。** 例: 「エラー表示のため赤 #C23B22 を追加。プロファイルに状態色の定義なし」

## 2. 設計メモ(実装前)

5〜10行で書いてから実装する。

```
目的 / 相手: …
使う軸: density 2, temperature 4, …(今回あえて動かす軸があれば理由)
色: bg / text / accent …(プロファイルの名前で)
書体: 見出し … / 本文 …
レイアウト: 一文の説明 + 必要なら ASCII ワイヤー
シグネチャー: 今回はどこで、どう効かせるか(一か所だけ)
Don't 照合: プロファイルの Don't と anti-slop.md を見て、該当なし / 該当あり→どう回避
```

照合で「同じお題を誰がやってもこうなる」部分を見つけたら、プロファイルの軸から別案を出して差し替える。

## 3. 実装

- 色・書体・角丸・余白は**必ず変数経由**で使う。直書きするとチェックで拾えず、プロファイル変更も効かない。
- コピーはプロファイルの `voice` に合わせる。CTA は何が起きるかを書く。
- 品質の床: レスポンシブ(360px幅まで)、`:focus-visible`、`prefers-reduced-motion`、本文コントラスト 4.5:1。

## 4. チェック

```bash
python scripts/check_profile.py --profile .design-taste/profile.md output.html [style.css ...]
# DESIGN.md もそのまま渡せる
python scripts/check_profile.py --profile DESIGN.md output.html
```

検出するもの:
- プロファイルのパレットにない色(近似色は許容。閾値は `--tolerance`)
- プロファイルにない font-family(CSS 変数 `var(--font-…)` は定義をたどって判定。スタックの2番目以降にある OS 標準書体(ヒラギノ・游・メイリオ・Segoe UI 等)と、プロファイルの `fallback_fonts` は許可)
- プロファイルの角丸リストにない border-radius(`var(--radius-…)` も解決して判定)
- プロファイルの `banned_patterns` に一致する記述(例: `linear-gradient`、`→`)
- anti-slop の典型的な記述(eyebrow 用の `text-transform: uppercase` + `letter-spacing` 等)を警告として

続けて、ブラウザで描画して品質の床を確かめる(Chrome / Edge / Chromium のどれかが必要。外部ライブラリは不要)。
**これは省略しない。通るまで完了としない。**

```bash
python scripts/gate.py run output.html [style.css ...]
```

`gate.py run` は描画チェック(360 / 768 / 1280px)とプロファイルチェックをまとめて走らせる。
Claude Code では `python scripts/gate.py install` でフックを入れておくと、HTML / CSS を編集したあと作業を終えようとした時点で
自動で走り、エラーがあれば終了が止まって直す点が返ってくる(3 回止めても直らなければ、残りをユーザーに表示して終わる)。
エラーの原因がプロファイルや DESIGN.md の方にあると考えたときは、勝手に書き換えずにユーザーに確認する。

描画チェックだけを単独で走らせることもできる。

```bash
python scripts/render_check.py output.html --width 360,768
```

- 指定した幅(既定 360px、カンマ区切りで複数)で横にはみ出していないか(はみ出している要素を挙げる)
- 文字と背景のコントラスト比が WCAG AA(本文 4.5:1、大きい文字 3:1)を満たすか
- 背景が画像やグラデーションの文字は計算できないので WARN になる。そこは目で見る
- ブラウザが見つからなければ render_check は終了コード 2 で止まり、gate はその旨を NOTE で伝える。その場合はスクリーンショットで代用し、確認できなかったことをユーザーに伝える

スクリプトは見た目の良し悪しは判断しない。可能ならスクリーンショットを撮り、次を目で確認する。
- 一目見て、プロファイルの「らしさ」の形容詞に当てはまるか
- シグネチャーが一か所で効いているか、他が静かか
- 日本語の組版(`japanese-typography.md`)

## 5. 報告

作ったものと一緒に、1〜3行で「プロファイルのどこをどう使ったか」を伝える。
例: 「温度4に合わせて背景をわずかに暖色にし、シグネチャーの手書き風下線は見出し1か所だけに使いました。」
ユーザーが修正を言葉にしやすくなり、Refine の精度が上がる。
