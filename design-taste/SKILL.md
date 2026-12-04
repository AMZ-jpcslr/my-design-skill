---
name: design-taste
description: Build and edit UI so it keeps looking like this person's or brand's design, not just "not AI-generated", and so a design they liked is not broken by the next edit. Keeps one Taste Profile per deliverable (site-wide rules plus per-screen variations), changes only what was asked (a copy-only request never touches layout or fonts), saves preferences only when the user opts in, and writes Japanese UI copy and typesetting in the site's own voice. Use when designing, restyling or editing any UI or its text (pages, forms, error messages, components, slides, HTML artifacts), when the user mentions their taste, brand, design preferences or a profile, or says a design feels generic or AI-like.
---

# design-taste

AIっぽさを消すだけでなく、**この人 / このブランドらしさ**に合わせ込み、**前に気に入ったデザインを次の修正で壊さない**ためのスキル。
中心にあるのは **Taste Profile**(好みとブランドを1枚にまとめたファイル)で、毎回それを読み、使い、本人が選んだときだけ育てる。

一つのプロファイルの中で、次の3段階を分けて扱う。

| 段階 | どこに持つか | 例(ポートフォリオ) |
|---|---|---|
| 案件全体で守るルール | プロファイルの軸・色・書体・Do / Don't | 色は3色、書体は IBM Plex Sans JP、角丸なし |
| 画面ごとの使い分け | プロファイルの `screens` と `## 画面ごとの使い分け` | 作品紹介は歯車や手描きを活かす(装飾4)。問い合わせフォームは読みやすさ優先(装飾1、丁寧な文言) |
| 今回だけの変更 | どこにも書かない(会話の中だけ) | 「このボタンだけ今回は大きく」 |

同じブランドらしさを保ちながら、全部を同じ見た目にはしない。

## 1. まずプロファイルを探す

**プロファイルは作るもの(Webサイト、ポートフォリオ、README の画像、スライドなど、用途は問わない)ごとに1つで、互いに完全に独立している。** 他のプロファイルや個人のファイルを重ねて読まない。

作っているファイルのフォルダから上にたどり、**いちばん近い1つだけ**を使う(同じフォルダでは 1 が 2 より優先)。

1. `<フォルダ>/.design-taste/profile.md`
2. `<フォルダ>/DESIGN.md`(Google Stitch の共通形式。スクリプトにそのまま渡せる)

たどるのは `.git` のあるフォルダ(リポジトリのルート)までで、ホームフォルダより上には出ない。
同じリポジトリの中でも、たとえば `site/` と `assets/readme-hero/` にそれぞれ `.design-taste/profile.md` を置けば、別々のプロファイルとして扱われる。

その上で、ユーザーが今回の会話で言ったことが最優先。ただし今回限りの指示はプロファイルに書き込まない(Refine で確認する)。

- 見つからない、または見つかったものが今回作るものとは別の用途のもの(例: サイト用のプロファイルしかないのに README の画像を作る)なら、**今回作るもの専用のプロファイルを Capture で新しく作る。** 置き場所は作るもののフォルダの `.design-taste/profile.md`(`scripts/new_profile.py --project <フォルダ>`)。どちらか迷うときは「既存の○○用のプロファイルを使うか、新しく作るか」を一度だけ聞く。`~/.design-taste/` や別のプロファイルを黙って使わない。
- 過去のプロファイルを出発点にしたいと言われたら、`scripts/new_profile.py --from <パス>` か `--from-template <名前>` で**コピー**して始める。コピーなので、以後どちらを育ててももう片方は変わらない。
- 書き込み(Capture の保存、Refine の決定ログ)は、今使っているプロファイルにだけ行う。

DESIGN.md とプロファイルの相互変換は `scripts/design_md.py`。

## 2. 既存のものを直すなら、範囲を決める

既存のページ・部品・文言を直す依頼では、**どのモードでも最初に `references/change-scope.md` を読み**、
範囲(copy 文言だけ / component 部品だけ / screen 画面だけ / whole 全体)を決めて一行で宣言してから直す。

- 迷ったら狭い方。「ボタンの文言だけ変えて」なら、配置も書体も色も触らない。
- 既存コードにあるプロファイル違反や AI っぽさは、頼まれていなければ直さず「気づいた点」として提案する。
- 終わったら「頼まれていない変更: N 件」を必ず報告する(`scripts/scope_check.py diff` で確かめる)。

## 3. モードを決める

| 状況 | モード | 読むファイル |
|---|---|---|
| 新しく何かのデザインを始める(サイト、画像、スライドなど) / 使えるプロファイルがない / 「好みを登録したい」「ブランドを覚えて」 | **Capture**(それ専用の profile.md をまっさらな状態から作る) | `references/capture.md`, `references/taste-axes.md` |
| プロファイルがあり、何かを作る / 直す | **Apply** | `references/apply.md`, `references/anti-slop.md`(直すときは `references/change-scope.md` も) |
| 作ったものへの感想・修正指示(「なんか違う」「もっと〇〇」) | **Refine** | `references/refine.md`, `references/taste-axes.md`, `references/change-scope.md` |
| 既存のデザインがプロファイルに合っているか見てほしい | **Audit** | `references/apply.md` の「チェック」節 |

日本語の文字が画面に出るなら、どのモードでも `references/japanese-typography.md` を読む。
ボタン・フォーム・エラー・完了などの日本語の文言を書く / 直すときは `references/japanese-ui-copy.md` も読む。

プロファイルがないまま「とりあえず作って」と言われた場合は、作業を止めない。
Quick Capture(`references/capture.md` の3問)だけ聞き、答えがなければ anti-slop ベースラインで作り、
作った後に「この結果をもとにプロファイルを作りますか」と一度だけ提案する。

## 4. 各モードの要点

### Capture(好みを採取する)
- 好みは言葉より**選択**で引き出す。抽象的な質問(「どんな雰囲気が好き?」)を最初にしない。
- 素材がある場合はまず素材から推定する: DESIGN.md は `scripts/design_md.py import` で下書きにし、既存サイトのCSS / HTML は `scripts/extract_tokens.py` で集計、スクリーンショットや参考URLは観察して軸に落とす。
- 言語化できない好みは **Probe**(対比的な見本を並べた選択テスト)で取る: `scripts/make_probe.py` でHTMLを生成して見せる。
- 結果は `templates/profile.md` の形式で保存し、ユーザーに要約を見せて確認を取る。DESIGN.md を使うプロジェクトなら `design_md.py export` で書き出しも提案する。

### Apply(プロファイルを適用して作る)
0. 作るページがプロファイルの `screens` のどれかに当たるなら、その画面の使い分け(軸・色・禁止の解除)を全体ルールに足して使う。
1. プロファイルを**今回のデザイントークン**(CSS変数)に変換する。プロファイル外の色・書体を足すなら理由を言う。
2. 短い設計メモ(色・書体・レイアウト・今回のシグネチャー)を書き、プロファイルの Don't と anti-slop リストに照らしてから実装する。
3. 実装後、`scripts/gate.py run <html>` で**範囲チェック、描画チェック(360 / 768 / 1280px のはみ出し・コントラスト)、プロファイル準拠チェックを通るまで直す**。描画とプロファイルは今回増えた問題だけを止める。通らないまま完了と言わない。Claude Code なら `scripts/gate.py install` でフックを入れておくと、終了時に自動で走り、通るまで終われなくなる。ブラウザがなくて描画チェックができなかったときは、そのことをユーザーに伝える。可能ならスクリーンショットを撮って目でも確認する。
4. 最後に「プロファイルのどの項目をどう使ったか」を1〜3行で伝える。ユーザーが修正の言葉を選びやすくなる。

### Refine(フィードバックから学ぶ)
- 曖昧な感想を**軸の移動**と**具体的な変更**に翻訳し、解釈を一行で確認してから直す(例:「上品に」→ 装飾量 −1、コントラスト −1、余白 +1)。
- **保存は本人が選んだときだけ。** 受け入れてもらえたら一度だけ「次からもこれで?」と聞き、「この画面だけ / サイト全体 / 今回だけ(保存しない)」から選んでもらう。返事がなければ保存しない。
- 同じ方向の指摘が2回続いたら、軸の値を変えるかを提案する(自動では変えない)。

## 5. 原則

- **頼まれた所だけを変える。** 良かれと思った「ついでの改善」は提案に回す。前に気に入ってもらったものを壊さないことが、新しく良くすることより優先。
- **ユーザーの言葉 > プロファイル > anti-slop の既定**。プロファイルが「クリーム背景にテラコッタ」を望むなら、それはAIっぽい既定値ではなくその人の選択として尊重する。
- 大胆さは一か所に使う(プロファイルの「シグネチャー」)。それ以外は静かに、規律正しく。
- 品質の床は黙って守る: レスポンシブ、キーボードフォーカス、`prefers-reduced-motion`、コントラスト比 4.5:1 以上。
- プロファイルは育つもの。ただし書き込むのはユーザーが「次からもこれで」と選んだものだけで、書いた内容は差分で見せる。

## ファイル構成

```
design-taste/
├── SKILL.md
├── references/
│   ├── anti-slop.md            AIっぽさの既定値リスト(ベースライン)
│   ├── taste-axes.md           テイスト7軸の定義と、言葉→軸の対応表
│   ├── capture.md              インタビュー・素材抽出・Probe の手順
│   ├── apply.md                プロファイル→トークン→実装→チェック
│   ├── refine.md               フィードバックの翻訳と、保存するかの聞き方
│   ├── change-scope.md         変更範囲(頼まれた所だけ変える)の決め方と確かめ方
│   ├── japanese-typography.md  和文組版と日本語UI特有の注意
│   └── japanese-ui-copy.md     日本語のボタン・フォーム・エラー文言をサイトの声で書く
├── templates/
│   └── profile.md              Taste Profile のテンプレート
├── scripts/
│   ├── extract_tokens.py       CSS/HTML から色・書体・角丸・余白を集計
│   ├── make_probe.py           好みテスト(Probe)HTML を生成
│   ├── check_profile.py        生成物のプロファイル準拠チェック
│   ├── render_check.py         描画してはみ出し(幅は複数指定可)とコントラストをチェック
│   ├── new_profile.py          プロジェクトにプロファイルを作る(別プロジェクト・ひな形からのコピーも)
│   ├── scope_check.py          変更範囲チェック(修正前後を比べ、宣言した範囲の外の変更を挙げる)
│   ├── gate.py                 完了ゲート(範囲+描画+プロファイル。今回増えた問題だけ止める。Claude Code のフックにもなる)
│   └── design_md.py            プロファイル ⇔ DESIGN.md の相互変換
└── examples/
    └── profile-example.md      記入例
```
