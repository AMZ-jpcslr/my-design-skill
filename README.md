# my-design-skill

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-hero/hero-dark.png">
  <img alt="design-taste: 好みに、合わせ込む。テイスト7軸を既定値から作者の好みの値へずらした図" src="assets/readme-hero/hero-light.png">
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

- プロファイルは**作るものごとに1つ**で、互いに混ざりません。Webサイト、ポートフォリオ、README の画像など用途は問いません
- 置き場所は作るもののフォルダの `.design-taste/profile.md`(または `DESIGN.md`)。作業中のファイルからいちばん近いものが使われます
  - 例: `site/.design-taste/profile.md` と `assets/readme-hero/.design-taste/profile.md` は別々のプロファイル
- 過去のプロファイルを出発点にするときはコピーして始めます。コピーなので、その後はそれぞれ別に育ちます

```bash
python design-taste/scripts/new_profile.py --project assets/readme-hero      # そのフォルダ専用の空のプロファイルを作る
python design-taste/scripts/new_profile.py --from ../shop/.design-taste/profile.md  # 別プロジェクトからコピー
python design-taste/scripts/new_profile.py --save-template mine             # ひな形として ~/.design-taste/templates/ に保存
python design-taste/scripts/new_profile.py --from-template mine             # ひな形からコピー
```

## DESIGN.md との連携

[DESIGN.md](https://github.com/google-labs-code/design.md) は、エージェントやデザインツールが共通で読むデザインシステムの形式です。
プロファイルを書き出せば他の道具でも同じ好みが効き、既存の DESIGN.md を取り込めば Capture の出発点になります。

```bash
python design-taste/scripts/design_md.py export --profile .design-taste/profile.md --out DESIGN.md
python design-taste/scripts/design_md.py import DESIGN.md --out .design-taste/profile.md
```

テイスト軸・禁止パターンなど DESIGN.md にない項目は本文の HTML コメントに入るので、往復しても失われません。
`check_profile.py --profile DESIGN.md` のように、DESIGN.md をそのままプロファイルとして使うこともできます。

## 完了ゲート(通るまで終われない)

Claude Code では、フックを入れると、HTML / CSS を編集したあと Claude が作業を終えようとした時点で
描画チェック(360 / 768 / 1280px のはみ出し、コントラスト)とプロファイルチェックが自動で走り、エラーがあれば終了が止まります。
3 回止めても直らなければ、残った問題をあなたに表示して終わります。

```bash
cd <project>
python <skills>/design-taste/scripts/gate.py install          # このプロジェクトだけ(.claude/settings.json)
python <skills>/design-taste/scripts/gate.py install --user   # 全プロジェクト(~/.claude/settings.json)
```

`.design-taste/gate-state.json`(編集したファイルの記録)は `.gitignore` に足しておくとよいです。
フックが使えない環境では `gate.py run out.html` で同じチェックを手で走らせます。

## スクリプト(Python 3.9+、外部ライブラリ不要)

```bash
# 既存サイトの CSS/HTML からトークン候補を集計
python design-taste/scripts/extract_tokens.py path/to/site/ --out tokens.json

# 好みテストの HTML を生成
python design-taste/scripts/make_probe.py --subject "家計簿アプリ" --out probe.html

# 生成物がプロファイルに沿っているかチェック(--profile を省くと out.html のプロジェクトのものを使う)
python design-taste/scripts/check_profile.py --profile design-taste/examples/profile-example.md out.html

# 描画してはみ出しとコントラストをチェック(Chrome / Edge / Chromium が必要)
python design-taste/scripts/render_check.py out.html --width 360,768

# 描画+プロファイルをまとめてチェック(完了ゲートと同じ内容)
python design-taste/scripts/gate.py run out.html
```

Windows でも出力は UTF-8 になります(`PYTHONUTF8=1` は不要です)。

## テスト

```bash
python -m unittest discover -s tests -v
```

`render_check.py` と完了ゲートの描画テストは、Chrome / Edge / Chromium が見つからない環境では自動でスキップされます。
