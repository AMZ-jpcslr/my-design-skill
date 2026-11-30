# README ヒーロー画像

`design-taste` スキル自身で作った README 用の画像です(ドッグフーディング)。

- プロファイル: 作者の個人プロファイル(`~/.design-taste/profile.md`、Probe と追加の質問で作成)を Apply モードで適用
  - 軸: density 2 / temperature 4 / contrast 5 / geometry 4 / ornament 5 / motion 5 / voice 3
  - 色と書体はプロファイルで「作るたびに決める」なので、軸から決定: 暖色寄りの背景、朱 `#C9381D` の円、黄土 `#F0AE32` の帯、Zen Kaku Gothic New
  - シグネチャー: 画面からはみ出す巨大な円 × 特大の見出し。右の7軸はこのプロファイルの値そのもの
- チェック: `check_profile.py`(個人プロファイル)0件、`render_check.py` 0件
- 静止画なので motion 5 は表現していません

再生成(リポジトリのルートで、Playwright が必要):

```bash
node assets/readme-hero/render.js   # hero-light.png / hero-dark.png(1280×640、2倍解像度)
```
