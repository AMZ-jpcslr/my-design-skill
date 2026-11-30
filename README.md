# my-design-skill

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-hero/hero-dark.png">
  <img alt="design-taste: 好みとブランドに、合わせ込む。テイスト7軸の既定値をプロファイルの値へずらす図" src="assets/readme-hero/hero-light.png">
</picture>

AIっぽさを消すだけでなく、**自分の好み・ブランドに合わせ込む**ためのデザインスキル `design-taste` の開発リポジトリです。

- コンセプト(たたき台): [docs/concept.md](docs/concept.md)
- スキル本体: [design-taste/SKILL.md](design-taste/SKILL.md)

## インストール

`design-taste/` フォルダをそのままスキルの置き場所にコピーします。

- Claude Code(個人): `~/.claude/skills/design-taste/`
- Claude Code(プロジェクト): `<project>/.claude/skills/design-taste/`
- Claude.ai: `design-taste/` を zip にしてスキルとしてアップロード

## 使い方の流れ

1. 「私のデザインの好みを登録したい」→ **Capture**。インタビュー、既存CSSの抽出、好みテスト(Probe)でプロファイルを作ります。
2. 「この LP を作って」→ **Apply**。プロファイルをトークンにして作り、`check_profile.py` で準拠チェックします。
3. 「もう少し上品に」→ **Refine**。感想を軸の移動に翻訳して直し、プロファイルの決定ログに残します。

プロファイルの置き場所:

- 個人の好み: `~/.design-taste/profile.md`
- ブランド: `<project>/.design-taste/profile.md`(個人より優先)

## スクリプト(Python 3.9+、外部ライブラリ不要)

```bash
# 既存サイトの CSS/HTML からトークン候補を集計
python design-taste/scripts/extract_tokens.py path/to/site/ --out tokens.json

# 好みテストの HTML を生成
python design-taste/scripts/make_probe.py --subject "家計簿アプリ" --out probe.html

# 生成物がプロファイルに沿っているかチェック
python design-taste/scripts/check_profile.py --profile design-taste/examples/profile-example.md out.html

# 描画して 360px のはみ出しとコントラストをチェック(Chrome / Edge / Chromium が必要)
python design-taste/scripts/render_check.py out.html
```

## テスト

```bash
python -m unittest discover -s tests -v
```

`render_check.py` のテストは、Chrome / Edge / Chromium が見つからない環境では自動でスキップされます。
