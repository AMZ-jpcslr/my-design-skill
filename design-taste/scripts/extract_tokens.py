#!/usr/bin/env python3
"""既存の CSS / HTML からデザイントークンの候補を集計する。

使い方:
  python extract_tokens.py site.css index.html [--out tokens.json]
  python extract_tokens.py src/            # フォルダなら .css .html などを再帰的に読む

色・書体・文字サイズ・行間・角丸・余白・影の出現回数を数えるだけで、解釈はしない。
役割(背景・文字・アクセント)の割り当ては references/capture.md に従ってエージェントが行う。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taste_lib import (  # noqa: E402
    force_utf8,
    COLOR_RE,
    GENERIC_FONTS,
    IGNORED_COLOR_WORDS,
    iter_declarations,
    parse_color,
    split_font_stack,
    to_hex,
    to_px,
)

EXTS = {".css", ".scss", ".html", ".htm", ".vue", ".svelte", ".jsx", ".tsx"}
SPACING_PROPS = re.compile(r"^(margin|padding|gap|row-gap|column-gap|inset|top|right|bottom|left)(-.*)?$")


def collect_files(paths):
    for p in map(Path, paths):
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.suffix.lower() in EXTS and "node_modules" not in f.parts:
                    yield f
        elif p.exists():
            yield p
        else:
            print(f"見つかりません: {p}", file=sys.stderr)


def extract(paths):
    colors, bg_colors, text_colors = Counter(), Counter(), Counter()
    fonts, sizes, line_heights, radii, spacing, shadows = (Counter() for _ in range(6))
    custom_props = {}

    for f in collect_files(paths):
        for selector, prop, value, _line in iter_declarations(f):
            if prop.startswith("--"):
                custom_props[prop] = value
            for m in COLOR_RE.finditer(value):
                if m.group(0).lower() in IGNORED_COLOR_WORDS:
                    continue
                c = parse_color(m.group(0))
                if not c:
                    continue
                hx = to_hex(c)
                colors[hx] += 1
                if prop in ("background", "background-color"):
                    bg_colors[hx] += 1
                elif prop == "color":
                    text_colors[hx] += 1
            if prop == "font-family":
                stack = split_font_stack(value)
                if stack and not stack[0].startswith("var("):
                    fonts[", ".join(stack)] += 1
            elif prop == "font-size":
                sizes[value] += 1
            elif prop == "line-height":
                line_heights[value] += 1
            elif prop.startswith("border") and prop.endswith("radius"):
                for part in value.split():
                    px = to_px(part)
                    radii[f"{px:g}px" if px is not None else part] += 1
            elif SPACING_PROPS.match(prop):
                for part in value.split():
                    px = to_px(part)
                    if px is not None and px > 0:
                        spacing[f"{px:g}px"] += 1
            elif prop == "box-shadow":
                shadows[value] += 1

    primary_fonts = Counter()
    for stack, n in fonts.items():
        for name in stack.split(", "):
            if name.lower() not in GENERIC_FONTS:
                primary_fonts[name] += n

    def top(counter, n=12):
        return [{"value": k, "count": v} for k, v in counter.most_common(n)]

    return {
        "colors": top(colors, 20),
        "background_colors": top(bg_colors),
        "text_colors": top(text_colors),
        "font_stacks": top(fonts),
        "font_names": top(primary_fonts),
        "font_sizes": top(sizes),
        "line_heights": top(line_heights),
        "radius": top(radii),
        "spacing": top(spacing, 16),
        "shadows": top(shadows, 6),
        "custom_properties": custom_props,
    }


def print_summary(result):
    def row(title, key, n=8):
        items = result[key][:n]
        if items:
            print(f"■ {title}")
            for it in items:
                print(f"   {it['count']:>4}  {it['value']}")

    row("色(全体)", "colors", 12)
    row("背景色", "background_colors")
    row("文字色", "text_colors")
    row("書体", "font_names")
    row("文字サイズ", "font_sizes")
    row("行間", "line_heights", 5)
    row("角丸", "radius")
    row("余白", "spacing", 12)
    row("影", "shadows", 4)
    if result["custom_properties"]:
        print(f"■ CSS変数: {len(result['custom_properties'])} 個(--out の JSON に全件)")


def main():
    force_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="CSS / HTML ファイル、またはフォルダ")
    ap.add_argument("--out", help="結果を JSON で保存するパス")
    args = ap.parse_args()

    result = extract(args.paths)
    print_summary(result)
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON を保存しました: {args.out}")


if __name__ == "__main__":
    main()
