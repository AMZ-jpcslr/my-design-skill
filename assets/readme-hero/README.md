# README ヒーロー画像

`design-taste` スキル自身で作った README 用の画像です(ドッグフーディング)。

- プロファイル: [`/.design-taste/profile.md`](../../.design-taste/profile.md)(Quick Capture を仮回答で埋めたもの)
- 元データ: `hero.html`(右の7軸は `design-taste/examples/profile-example.md` の値)
- チェック: `check_profile.py` 0件、`render_check.py` 0件

再生成(リポジトリのルートで、Playwright が必要):

```bash
node assets/readme-hero/render.js   # hero-light.png / hero-dark.png(1280×640、2倍解像度)
```
