#!/usr/bin/env python3
"""生成した HTML / CSS が Taste Profile に沿っているかを調べる。

使い方:
  python check_profile.py --profile .design-taste/profile.md out.html [style.css ...]
  # 個人 + ブランドを重ねる(後ろが優先)
  python check_profile.py --profile ~/.design-taste/profile.md --profile .design-taste/profile.md out.html

結果:
  ERROR  プロファイルの tokens / banned_patterns に反するもの(終了コード 1)
  WARN   anti-slop の典型パターン。プロファイルが望んでいるなら無視してよい
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taste_lib import (  # noqa: E402
    COLOR_RE,
    GENERIC_FONTS,
    IGNORED_COLOR_WORDS,
    delta_e,
    iter_declarations,
    line_of,
    load_profile,
    merge_profiles,
    parse_color,
    split_font_stack,
    to_hex,
    to_px,
)

# anti-slop の典型パターン(references/anti-slop.md の機械で拾える部分)
SLOP_TEXT_PATTERNS = [
    (re.compile(r"[^\s<>]\s?→\s*</(a|button)>|→\s*</(a|button)>"), "リンク/ボタン文言の末尾に「→」"),
    (re.compile(r">[^<]{1,40}\s·\s[^<]{1,40}\s·\s[^<]{1,40}<"), "「A · B · C」の中黒区切りメタ情報"),
    (re.compile(r">\s*0[1-9]\s*<"), "01 / 02 形式の番号(内容が手順でなければ不要)"),
    (re.compile(r">\s*(ABOUT|SERVICES?|CONTACT|WORKS|NEWS|COMPANY)\s*<"), "意味のない英字の飾り見出し"),
]


def check(profile: dict, files, tolerance: float):
    errors, warns = [], []

    palette = {}
    for role, value in profile.get("colors", {}).items():
        c = parse_color(str(value)) if value else None
        if c:
            palette[role] = c
    allowed_fonts = {str(v).strip().strip("\"'").lower() for v in profile.get("fonts", {}).values() if v}
    allowed_fonts |= {str(v).lower() for v in profile.get("allowed_fonts", []) or []}
    allowed_radius = [float(r) for r in profile.get("radius", []) if isinstance(r, (int, float))]
    banned = [str(b) for b in profile.get("banned_patterns", []) if b]

    for f in files:
        path = Path(f)
        text = path.read_text(encoding="utf-8", errors="replace")
        rules: dict[str, dict[str, str]] = {}
        shadow_count, gradient_count = 0, 0

        for selector, prop, value, line in iter_declarations(path):
            loc = f"{path.name}:{line}"
            rules.setdefault(f"{selector}@{line}", {})[prop] = value

            # 色
            if palette:
                for m in COLOR_RE.finditer(value):
                    if m.group(0).lower() in IGNORED_COLOR_WORDS:
                        continue
                    c = parse_color(m.group(0))
                    if not c or c[3] == 0:
                        continue
                    if c[3] < 0.35:
                        # 影やオーバーレイ用の薄い色はパレット外でもエラーにしない
                        continue
                    role, best = min(((r, delta_e(c, p)) for r, p in palette.items()), key=lambda x: x[1])
                    if best > tolerance:
                        errors.append(
                            f"{loc}  色 {to_hex(c)} はパレット外(最も近いのは {role} {to_hex(palette[role])}、色差 {best:.1f})  [{prop}]"
                        )

            # 書体
            if prop == "font-family" and allowed_fonts:
                for name in split_font_stack(value):
                    low = name.lower()
                    if low.startswith("var(") or low in GENERIC_FONTS or low in allowed_fonts:
                        continue
                    errors.append(f"{loc}  書体「{name}」はプロファイルにない  [{selector}]")

            # 角丸
            if prop.startswith("border") and prop.endswith("radius") and allowed_radius:
                for part in value.split():
                    if part.startswith("var(") or part == "/":
                        continue
                    if part.endswith("%"):
                        if max(allowed_radius) < 999:
                            warns.append(f"{loc}  角丸 {part}(円形)。プロファイルに 999 がない")
                        continue
                    px = to_px(part)
                    if px is None:
                        continue
                    if not any(abs(px - r) < 0.5 or (r >= 999 and px >= 100) for r in allowed_radius):
                        errors.append(f"{loc}  角丸 {px:g}px はプロファイル外(許可: {', '.join(f'{r:g}' for r in allowed_radius)})")

            # anti-slop: 宣言単位
            if prop == "box-shadow" and value != "none":
                shadow_count += 1
                if re.search(r"rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0?\.1\s*\)", value):
                    warns.append(f"{loc}  定番の薄い影 rgba(0,0,0,.1)")
            if "gradient(" in value:
                gradient_count += 1

        # anti-slop: ルール単位
        for key, decls in rules.items():
            sel, _, line = key.rpartition("@")
            if decls.get("text-transform") == "uppercase" and "letter-spacing" in decls:
                warns.append(f"{path.name}:{line}  全大文字+字間の eyebrow ラベル  [{sel}]")

        if shadow_count >= 4:
            warns.append(f"{path.name}  box-shadow が {shadow_count} 箇所。全カードに同じ影になっていないか")
        if gradient_count >= 3:
            warns.append(f"{path.name}  グラデーションが {gradient_count} 箇所")

        # 禁止パターン(プロファイル指定)
        for pat in banned:
            for m in re.finditer(re.escape(pat), text):
                errors.append(f"{path.name}:{line_of(text, m.start())}  禁止パターン「{pat}」")

        # anti-slop: 本文テキスト
        if path.suffix.lower() in (".html", ".htm"):
            for rx, label in SLOP_TEXT_PATTERNS:
                for m in rx.finditer(text):
                    warns.append(f"{path.name}:{line_of(text, m.start())}  {label}")

    return errors, warns


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", action="append", required=True, help="プロファイル。複数指定で後ろが優先")
    ap.add_argument("--tolerance", type=float, default=6.0, help="パレットとみなす色差(CIE76)。既定 6")
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()

    profile = merge_profiles(*(load_profile(p) for p in args.profile))
    errors, warns = check(profile, args.files, args.tolerance)

    # 同じ指摘の重複を除く
    errors = list(dict.fromkeys(errors))
    warns = list(dict.fromkeys(warns))
    for e in errors:
        print(f"ERROR  {e}")
    for w in warns:
        print(f"WARN   {w}")
    print(f"\n{len(errors)} 件のエラー、{len(warns)} 件の警告(プロファイル: {profile.get('name') or '名前なし'})")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
