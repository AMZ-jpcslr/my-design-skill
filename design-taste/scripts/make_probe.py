#!/usr/bin/env python3
"""好みテスト(Probe)の HTML を生成する。

各テイスト軸について、同じ内容を両極端の2案(A / B)で見せ、5段階で選んでもらう。
回答はページ下部で profile.md の axes: ブロックとしてコピーできる。

使い方:
  python make_probe.py --subject "家計簿アプリ" --out probe.html
  python make_probe.py --subject "地域の工務店" --axes density,temperature,geometry --out probe.html
"""
from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taste_lib import force_utf8  # noqa: E402

BASE = {
    "bg": "#F6F6F3", "fg": "#26282B", "muted": "#6B6F75", "accent": "#3D5A80", "line": "#D8D8D2",
    "radius": "6px", "btn-radius": "6px", "pad": "24px", "gap": "12px",
    "title": "22px", "title-w": "600", "body": "15px",
    "font": '"Zen Kaku Gothic New", sans-serif', "deco": "none", "shadow": "none",
}

# 各軸: (表示名, 質問, A の上書き, B の上書き, 内容オプション A, 内容オプション B)
AXES = {
    "density": (
        "密度", "情報の量と余白、どちらが落ち着きますか",
        {"pad": "44px", "gap": "20px", "body": "16px"},
        {"pad": "14px", "gap": "6px", "body": "13px", "title": "17px"},
        {"items": 1}, {"items": 5},
    ),
    "temperature": (
        "温度", "理知的な冷たさと、人肌の温かさ、どちらが近いですか",
        {"bg": "#F2F5F8", "fg": "#17212B", "accent": "#2F6690", "line": "#CDD6DF",
         "font": '"IBM Plex Sans JP", sans-serif'},
        {"bg": "#FAF3E8", "fg": "#3A2B1F", "accent": "#A8641E", "line": "#E4D5BF",
         "font": '"Zen Kaku Gothic New", sans-serif'},
        {}, {},
    ),
    "contrast": (
        "コントラスト", "穏やかな差と、はっきりした差、どちらが好きですか",
        {"fg": "#4A4E55", "title": "19px", "title-w": "500", "accent": "#7E8FA6"},
        {"bg": "#FFFFFF", "fg": "#000000", "title": "34px", "title-w": "900", "accent": "#000000"},
        {}, {},
    ),
    "geometry": (
        "形状", "直線的なものと、丸みのあるもの、どちらが近いですか",
        {"radius": "0px", "btn-radius": "0px"},
        {"radius": "22px", "btn-radius": "999px", "font": '"Zen Maru Gothic", sans-serif'},
        {}, {},
    ),
    "ornament": (
        "装飾", "構造だけのものと、グラフィカルなもの、どちらが好きですか",
        {},
        {"deco": "radial-gradient(circle at 1px 1px, rgba(61,90,128,.22) 1px, transparent 0) 0 0/12px 12px",
         "shadow": "6px 6px 0 #3D5A80"},
        {}, {"badge": True},
    ),
    "motion": (
        "動き", "マウスを乗せてみてください。静かなものと、反応するもの、どちらが好みですか",
        {}, {}, {}, {"motion": True},
    ),
    "voice": (
        "声", "言葉づかいは、どちらが近いですか",
        {}, {}, {"voice": "formal"}, {"voice": "casual"},
    ),
}

COPY = {
    "formal": ("ご案内", "{s}の最新情報をお届けします。内容をご確認のうえ、お手続きください。", "内容を確認する"),
    "neutral": ("今月のまとめ", "{s}の今月の動きを一覧にしました。気になる項目から確認できます。", "一覧を見る"),
    "casual": ("今月どうだった?", "{s}の今月の動き、ざっくりまとめておきました。気になるところから見てみてください!", "見てみる"),
}
ITEMS = ["先月との比較", "よく使われた項目", "これからの予定", "お知らせ", "設定の見直し"]


def specimen(subject: str, overrides: dict, opts: dict) -> str:
    vars_ = {**BASE, **overrides}
    style = ";".join(f"--{k}:{v}" for k, v in vars_.items())
    title, body, cta = COPY[opts.get("voice", "neutral")]
    body = body.format(s=html.escape(subject))
    items = opts.get("items", 3)
    lis = "".join(f"<li>{x}</li>" for x in ITEMS[:items]) if items > 1 else ""
    badge = '<span class="badge">新着</span>' if opts.get("badge") else ""
    cls = "spec motion" if opts.get("motion") else "spec"
    return (
        f'<div class="{cls}" style=\'{style}\'>{badge}'
        f'<h3>{title}</h3><p>{body}</p>'
        + (f"<ul>{lis}</ul>" if lis else "")
        + f'<button type="button">{cta}</button></div>'
    )


def build(subject: str, axes: list[str]) -> str:
    rows = []
    for key in axes:
        name, question, a, b, oa, ob = AXES[key]
        radios = "".join(
            f'<label><input type="radio" name="{key}" value="{v}"{" checked" if v == 3 else ""}>'
            f"<span>{t}</span></label>"
            for v, t in [(1, "はっきりA"), (2, "A寄り"), (3, "どちらでもない"), (4, "B寄り"), (5, "はっきりB")]
        )
        rows.append(f"""
<section class="axis" data-axis="{key}">
  <h2>{name}</h2>
  <p class="q">{question}</p>
  <div class="pair">
    <figure><figcaption>A</figcaption>{specimen(subject, a, oa)}</figure>
    <figure><figcaption>B</figcaption>{specimen(subject, b, ob)}</figure>
  </div>
  <fieldset><legend class="sr">{name}の回答</legend>{radios}</fieldset>
</section>""")

    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>好みテスト</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+JP:wght@400;600&family=Zen+Kaku+Gothic+New:wght@400;500;700;900&family=Zen+Maru+Gothic:wght@500;700&display=swap" rel="stylesheet">
<style>
  :root {{ --page:#FFFFFF; --ink:#1E2124; --sub:#5F646B; --rule:#E3E3DE; --sel:#3D5A80; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --page:#16181B; --ink:#ECEDEE; --sub:#A3A8AE; --rule:#2E3237; --sel:#9DB4D3; }} }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--page); color:var(--ink);
         font-family:"Zen Kaku Gothic New", sans-serif; line-height:1.8; }}
  main {{ max-width:960px; margin:0 auto; padding:48px 16px 96px; }}
  header {{ padding-bottom:24px; }}
  header h1 {{ font-size:28px; margin:0 0 8px; font-weight:700; }}
  header p {{ color:var(--sub); margin:0; max-width:36em; }}
  .axis {{ border-top:1px solid var(--rule); padding:40px 0; }}
  .axis h2 {{ font-size:20px; margin:0; }}
  .q {{ color:var(--sub); margin:4px 0 20px; }}
  .pair {{ display:grid; grid-template-columns:1fr 1fr; gap:20px; }}
  figure {{ margin:0; display:flex; flex-direction:column; }}
  figcaption {{ font-weight:700; color:var(--sub); margin-bottom:6px; }}
  fieldset {{ border:0; padding:0; margin:20px 0 0; display:flex; flex-wrap:wrap; gap:8px; }}
  fieldset label {{ cursor:pointer; }}
  fieldset input {{ position:absolute; opacity:0; }}
  fieldset span {{ display:inline-block; padding:6px 14px; border:1px solid var(--rule); border-radius:4px; }}
  fieldset input:checked + span {{ border-color:var(--sel); color:var(--sel); font-weight:700; }}
  fieldset input:focus-visible + span {{ outline:2px solid var(--sel); outline-offset:2px; }}
  .sr {{ position:absolute; width:1px; height:1px; overflow:hidden; clip:rect(0 0 0 0); }}
  .result {{ border-top:1px solid var(--rule); padding-top:40px; }}
  .result pre {{ background:color-mix(in srgb, var(--ink) 6%, transparent); padding:16px; border-radius:4px; overflow:auto; }}
  .result button {{ font:inherit; padding:8px 18px; border-radius:4px; border:1px solid var(--sel);
                   background:var(--sel); color:var(--page); cursor:pointer; }}
  /* 見本 */
  .spec {{ position:relative; background:var(--bg); background-image:none; color:var(--fg); font-family:var(--font);
          padding:var(--pad); border:1px solid var(--line); border-radius:var(--radius);
          box-shadow:var(--shadow); flex:1; }}
  .spec::before {{ content:""; position:absolute; inset:0; border-radius:inherit; background:var(--deco); pointer-events:none; }}
  .spec > * {{ position:relative; }}
  .spec h3 {{ font-size:var(--title); font-weight:var(--title-w); line-height:1.35; margin:0 0 var(--gap); }}
  .spec p {{ font-size:var(--body); margin:0 0 var(--gap); line-height:1.8; }}
  .spec ul {{ font-size:var(--body); margin:0 0 var(--gap); padding-left:1.2em; line-height:1.6; }}
  .spec button {{ font:inherit; font-size:var(--body); font-weight:700; padding:.6em 1.3em; cursor:pointer;
                 background:var(--accent); color:var(--bg); border:0; border-radius:var(--btn-radius); }}
  .badge {{ display:inline-block; font-size:12px; font-weight:700; padding:2px 10px; margin-bottom:10px;
           background:var(--accent); color:var(--bg); border-radius:var(--btn-radius); }}
  .motion button {{ transition:transform .25s cubic-bezier(.3,1.6,.5,1), box-shadow .25s; }}
  .motion:hover button {{ transform:translateY(-3px) scale(1.04); box-shadow:0 6px 0 rgba(0,0,0,.18); }}
  .motion h3 {{ transition:letter-spacing .4s; }}
  .motion:hover h3 {{ letter-spacing:.04em; }}
  @media (prefers-reduced-motion: reduce) {{ .motion * {{ transition:none !important; }} }}
  @media (max-width:640px) {{ .pair {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
<main>
  <header>
    <h1>好みテスト: {html.escape(subject)}</h1>
    <p>各行の A と B を見比べて、直感で近い方を選んでください。正解はありません。迷ったら「どちらでもない」で大丈夫です。</p>
  </header>
  {''.join(rows)}
  <section class="result">
    <h2>回答</h2>
    <p class="q">この内容をそのまま伝えるか、コピーしてプロファイルに貼り付けてください。</p>
    <pre id="out"></pre>
    <button type="button" id="copy">回答をコピーする</button>
  </section>
</main>
<script>
  const out = document.getElementById('out');
  function render() {{
    const lines = ['axes:'];
    document.querySelectorAll('.axis').forEach(s => {{
      const v = s.querySelector('input:checked');
      lines.push('  ' + s.dataset.axis + ': ' + (v ? v.value : 3));
    }});
    out.textContent = lines.join('\\n');
  }}
  document.addEventListener('change', render);
  document.getElementById('copy').addEventListener('click', async e => {{
    try {{ await navigator.clipboard.writeText(out.textContent); e.target.textContent = 'コピーしました'; }}
    catch {{ e.target.textContent = 'コピーできませんでした。上の文字を選択してください'; }}
  }});
  render();
</script>
</body>
</html>
"""


def main():
    force_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--subject", default="このサービス", help="見本に入れる題材(例: 家計簿アプリ)")
    ap.add_argument("--axes", default=",".join(AXES), help=f"使う軸をカンマ区切りで。既定: {','.join(AXES)}")
    ap.add_argument("--out", default="probe.html")
    args = ap.parse_args()

    axes = [a.strip() for a in args.axes.split(",") if a.strip()]
    unknown = [a for a in axes if a not in AXES]
    if unknown:
        ap.error(f"不明な軸: {', '.join(unknown)}(使える軸: {', '.join(AXES)})")
    Path(args.out).write_text(build(args.subject, axes), encoding="utf-8")
    print(f"好みテストを保存しました: {args.out}({len(axes)} 軸)")


if __name__ == "__main__":
    main()
