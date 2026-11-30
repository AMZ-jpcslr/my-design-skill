---
name: design-taste
description: Build UI that looks like it was made for this person or brand, not just "not AI-generated". Captures personal taste and brand rules into a reusable Taste Profile, applies it when designing pages, components, slides or HTML artifacts, and learns from feedback such as "もっと上品に" or "this feels off". Use when designing or restyling any UI, when the user mentions their taste, brand, design preferences, or a profile, or says a design feels generic or AI-like.
---

# design-taste

AIっぽさを消すだけでなく、**この人 / このブランドらしさ**に合わせ込むためのスキル。
中心にあるのは **Taste Profile**(好みとブランドを1枚にまとめたファイル)で、毎回それを読み、使い、育てる。

## 1. まずプロファイルを探す

次の順に探し、見つかったものを全部読む。後ろのものほど優先(上書き)される。

1. `~/.design-taste/profile.md` … 個人の好み
2. `<プロジェクトルート>/.design-taste/profile.md` … ブランド・プロダクトの規定
3. ユーザーが今回の会話で指定したファイルや指示 … 最優先

ブランド規定(2)が決めている項目は個人の好み(1)で上書きしない。2が決めていない空白部分にだけ1を効かせる。

## 2. モードを決める

| 状況 | モード | 読むファイル |
|---|---|---|
| プロファイルがない / 「好みを登録したい」「ブランドを覚えて」 | **Capture** | `references/capture.md`, `references/taste-axes.md` |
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
- 素材がある場合はまず素材から推定する: 既存サイトのCSS / HTML は `scripts/extract_tokens.py` で集計、スクリーンショットや参考URLは観察して軸に落とす。
- 言語化できない好みは **Probe**(対比的な見本を並べた選択テスト)で取る: `scripts/make_probe.py` でHTMLを生成して見せる。
- 結果は `templates/profile.md` の形式で保存し、ユーザーに要約を見せて確認を取る。

### Apply(プロファイルを適用して作る)
1. プロファイルを**今回のデザイントークン**(CSS変数)に変換する。プロファイル外の色・書体を足すなら理由を言う。
2. 短い設計メモ(色・書体・レイアウト・今回のシグネチャー)を書き、プロファイルの Don't と anti-slop リストに照らしてから実装する。
3. 実装後、`scripts/check_profile.py` でプロファイル準拠を、`scripts/render_check.py` で 360px のはみ出しとコントラストをチェックし、違反を直す。可能ならスクリーンショットを撮って目でも確認する。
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
│   └── render_check.py         描画して 360px のはみ出しとコントラストをチェック
└── examples/
    └── profile-example.md      記入例
```
