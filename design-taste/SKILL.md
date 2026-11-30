---
name: design-taste
description: Build UI that looks like it was made for this person or brand, not just "not AI-generated". Captures personal taste and brand rules into a reusable Taste Profile, applies it when designing pages, components, slides or HTML artifacts, and learns from feedback such as "もっと上品に" or "this feels off". Use when designing or restyling any UI, when the user mentions their taste, brand, design preferences, or a profile, or says a design feels generic or AI-like.
---

# design-taste

AIっぽさを消すだけでなく、**この人 / このブランドらしさ**に合わせ込むためのスキル。
中心にあるのは **Taste Profile**(好みとブランドを1枚にまとめたファイル)で、毎回それを読み、使い、育てる。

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

## 2. モードを決める

| 状況 | モード | 読むファイル |
|---|---|---|
| 新しく何かのデザインを始める(サイト、画像、スライドなど) / 使えるプロファイルがない / 「好みを登録したい」「ブランドを覚えて」 | **Capture**(それ専用の profile.md をまっさらな状態から作る) | `references/capture.md`, `references/taste-axes.md` |
| プロファイルがあり、何かを作る / 直す | **Apply** | `references/apply.md`, `references/anti-slop.md` |
| 作ったものへの感想・修正指示(「なんか違う」「もっと〇〇」) | **Refine** | `references/refine.md`, `references/taste-axes.md` |
| 既存のデザインがプロファイルに合っているか見てほしい | **Audit** | `references/apply.md` の「チェック」節 |

日本語の文字が画面に出るなら、どのモードでも `references/japanese-typography.md` を読む。

プロファイルがないまま「とりあえず作って」と言われた場合は、作業を止めない。
Quick Capture(`references/capture.md` の3問)だけ聞き、答えがなければ anti-slop ベースラインで作り、
作った後に「この結果をもとにプロファイルを作りますか」と一度だけ提案する。

## 3. 各モードの要点

### Capture(好みを採取する)
- 好みは言葉より**選択**で引き出す。抽象的な質問(「どんな雰囲気が好き?」)を最初にしない。
- 素材がある場合はまず素材から推定する: DESIGN.md は `scripts/design_md.py import` で下書きにし、既存サイトのCSS / HTML は `scripts/extract_tokens.py` で集計、スクリーンショットや参考URLは観察して軸に落とす。
- 言語化できない好みは **Probe**(対比的な見本を並べた選択テスト)で取る: `scripts/make_probe.py` でHTMLを生成して見せる。
- 結果は `templates/profile.md` の形式で保存し、ユーザーに要約を見せて確認を取る。DESIGN.md を使うプロジェクトなら `design_md.py export` で書き出しも提案する。

### Apply(プロファイルを適用して作る)
1. プロファイルを**今回のデザイントークン**(CSS変数)に変換する。プロファイル外の色・書体を足すなら理由を言う。
2. 短い設計メモ(色・書体・レイアウト・今回のシグネチャー)を書き、プロファイルの Don't と anti-slop リストに照らしてから実装する。
3. 実装後、`scripts/gate.py run <html>` で**描画チェック(360 / 768 / 1280px のはみ出し・コントラスト)とプロファイル準拠チェックを通るまで直す**。通らないまま完了と言わない。Claude Code なら `scripts/gate.py install` でフックを入れておくと、終了時に自動で走り、通るまで終われなくなる。ブラウザがなくて描画チェックができなかったときは、そのことをユーザーに伝える。可能ならスクリーンショットを撮って目でも確認する。
4. 最後に「プロファイルのどの項目をどう使ったか」を1〜3行で伝える。ユーザーが修正の言葉を選びやすくなる。

### Refine(フィードバックから学ぶ)
- 曖昧な感想を**軸の移動**と**具体的な変更**に翻訳し、解釈を一行で確認してから直す(例:「上品に」→ 装飾量 −1、コントラスト −1、余白 +1)。
- 直した結果を受け入れてもらえたら、プロファイルの「決定ログ」に日付・きっかけ・変更・理由を追記する。今回限りの指示か、今後もそうしたいかが曖昧なら一度だけ聞く。
- 同じ方向の指摘が2回続いたら、軸の値そのものを更新する。

## 4. 原則

- **ユーザーの言葉 > プロファイル > anti-slop の既定**。プロファイルが「クリーム背景にテラコッタ」を望むなら、それはAIっぽい既定値ではなくその人の選択として尊重する。
- 大胆さは一か所に使う(プロファイルの「シグネチャー」)。それ以外は静かに、規律正しく。
- 品質の床は黙って守る: レスポンシブ、キーボードフォーカス、`prefers-reduced-motion`、コントラスト比 4.5:1 以上。
- プロファイルは育つもの。勝手に書き換えず、追記するときは必ずユーザーに見せる。

## ファイル構成

```
design-taste/
├── SKILL.md
├── references/
│   ├── anti-slop.md            AIっぽさの既定値リスト(ベースライン)
│   ├── taste-axes.md           テイスト7軸の定義と、言葉→軸の対応表
│   ├── capture.md              インタビュー・素材抽出・Probe の手順
│   ├── apply.md                プロファイル→トークン→実装→チェック
│   ├── refine.md               フィードバックの翻訳と決定ログ
│   └── japanese-typography.md  和文組版と日本語UI特有の注意
├── templates/
│   └── profile.md              Taste Profile のテンプレート
├── scripts/
│   ├── extract_tokens.py       CSS/HTML から色・書体・角丸・余白を集計
│   ├── make_probe.py           好みテスト(Probe)HTML を生成
│   ├── check_profile.py        生成物のプロファイル準拠チェック
│   ├── render_check.py         描画してはみ出し(幅は複数指定可)とコントラストをチェック
│   ├── new_profile.py          プロジェクトにプロファイルを作る(別プロジェクト・ひな形からのコピーも)
│   ├── gate.py                 完了ゲート(描画+プロファイルをまとめて実行。Claude Code の Stop フックにもなる)
│   └── design_md.py            プロファイル ⇔ DESIGN.md の相互変換
└── examples/
    └── profile-example.md      記入例
```
