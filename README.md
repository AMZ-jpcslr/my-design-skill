# my-design-skill

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-hero/hero-dark.png">
  <img alt="design-taste: 好みに、合わせ込む。テイスト7軸を既定値から作者の好みの値へずらした図" src="assets/readme-hero/hero-light.png">
</picture>

AIっぽさを消すだけでなく、**自分の好み・ブランドに合わせ込み、前に気に入ったデザインを次の修正で壊さない**ためのデザインスキル `design-taste` の開発リポジトリです。

- **頼んだ所だけ変える**: 「ボタンの文言だけ変えて」と言えば、配置も書体も色も触りません。修正前後を機械で比べ、範囲外の変更があれば完了させません
- **案件全体のルールと、画面ごとの使い分けを分ける**: 作品紹介は装飾多め、問い合わせフォームは読みやすさ優先、のように、同じブランドらしさのまま画面ごとに変えられます
- **覚えるのは本人が選んだものだけ**: 「次からもこれで」と選んだ好みだけをプロファイルに残します
- **日本語の Web 向け**: 和文組版と、エラー文言(何が起きたか+何を直せば送れるか)などの日本語 UI の文言を、そのサイトの声で書きます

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
3. 「もう少し上品に」→ **Refine**。感想を軸の移動に翻訳して直し、「次からもこれで?」と聞いて、選ばれたときだけプロファイルに残します。
4. 「エラー文を分かりやすくして」→ 範囲を **文言だけ** と宣言して、文言だけを直します。直さなかった気づきは提案として返します。

## 頼んだ所だけ変える(変更範囲チェック)

```bash
python design-taste/scripts/scope_check.py declare --level copy --files contact.html   # copy / component / screen / whole
python design-taste/scripts/scope_check.py diff                                       # 範囲外の変更を挙げる(あれば終了コード 1)
```

修正前の内容は、宣言時(またはフックで編集の直前)に `.design-taste/state/` に控えます。控えがなければ git の HEAD と比べます。

## 画面ごとの使い分け

プロファイルの `screens` に、全体ルールの上で画面ごとに変える所を書きます。別のプロファイルを重ねるのではなく、同じ1枚の中の節です。

```yaml
screens:
  works:
    match: ["works/*.html"]
    axes: {ornament: 4}
    allow_patterns: ["<svg"]
  contact:
    match: ["contact.html"]
    axes: {ornament: 1, voice: 2}
    colors: {error: "#B3261E"}
```

`check_profile.py` と完了ゲートは、ページごとにその画面の設定を足して判定します。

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
変更範囲チェック、描画チェック(360 / 768 / 1280px のはみ出し、コントラスト)、プロファイルチェックが自動で走り、エラーがあれば終了が止まります。
描画とプロファイルは**今回の変更で増えた問題だけ**を止めます。前からある問題を直させると、頼んでいない所まで変わってしまうためです(件数はメモで返り、`gate.py run --all` で一覧できます)。
既存のファイルを変えたのに範囲が宣言されていなければ、宣言するよう止めます。
3 回止めても直らなければ、残った問題をあなたに表示して終わります。

```bash
cd <project>
python <skills>/design-taste/scripts/gate.py install          # このプロジェクトだけ(.claude/settings.json)
python <skills>/design-taste/scripts/gate.py install --user   # 全プロジェクト(~/.claude/settings.json)
```

作業中の記録は `.design-taste/state/` に置かれ、そのフォルダ自身の `.gitignore` で git から外れます。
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
