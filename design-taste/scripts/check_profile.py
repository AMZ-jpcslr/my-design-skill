#!/usr/bin/env python3
"""生成した HTML / CSS が Taste Profile に沿っているかを調べる。

使い方:
  # --profile を省くと、out.html が属するプロジェクトのプロファイルを使う
  # (<プロジェクト>/.design-taste/profile.md、なければ <プロジェクト>/DESIGN.md。他のプロジェクトや ~/ のファイルは混ぜない)
  python check_profile.py out.html [style.css ...]
  python check_profile.py --profile .design-taste/profile.md out.html
  python check_profile.py --profile DESIGN.md out.html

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
    force_utf8,
    COLOR_RE,
    GENERIC_FONTS,
    SYSTEM_FALLBACK_FONTS,
    collect_custom_properties,
    resolve_vars,
    IGNORED_COLOR_WORDS,
    delta_e,
    iter_declarations,
    line_of,
    load_profile,
    find_project_profile,
    parse_color,
    profile_for_page,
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
    fallback_fonts = {str(v).strip().strip("\"'").lower() for v in profile.get("fallback_fonts", []) or []}
    banned = [str(b) for b in profile.get("banned_patterns", []) if b]
    # CSS 変数は渡された全ファイルの定義から解決する(style.css で定義し index.html で使う、などに対応)
    custom_props = collect_custom_properties(files)

    for f in files:
        path = Path(f)
        text = path.read_text(encoding="utf-8", errors="replace")
        rules: dict[int, dict] = {}
        shadow_count, gradient_count = 0, 0

        for selector, prop, value, line, rule_id in iter_declarations(path, with_rule=True):
            loc = f"{path.name}:{line}"
            # ルール単位の判定用。キーはルールの開始位置(宣言ごとに行が違う複数行 CSS でも1つにまとまる)
            entry = rules.setdefault(rule_id, {"selector": selector, "line": line, "decls": {}})
            entry["decls"][prop] = value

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

            # 書体(CSS 変数は定義をたどって解決してから判定する)
            if prop == "font-family" and allowed_fonts:
                for resolved in resolve_vars(value, custom_props):
                    via = f"(var 経由: {value})" if resolved != value else ""
                    stack = split_font_stack(resolved)
                    for i, name in enumerate(stack):
                        low = name.lower()
                        if low.startswith("unresolved("):
                            warns.append(f"{loc}  変数 {low[11:].rstrip(')')} の定義が見つからず、書体を判定できない  [{selector}]")
                            continue
                        if low in GENERIC_FONTS or low in allowed_fonts:
                            continue
                        if i > 0 and (low in SYSTEM_FALLBACK_FONTS or low in fallback_fonts):
                            continue  # 2番目以降の OS 標準書体は保険なので許可
                        errors.append(f"{loc}  書体「{name}」はプロファイルにない{via}  [{selector}]")

            # 角丸(CSS 変数は解決してから判定する)
            if prop.startswith("border") and prop.endswith("radius") and allowed_radius:
                for resolved in resolve_vars(value, custom_props):
                    via = f"(var 経由: {value})" if resolved != value else ""
                    for part in resolved.split():
                        if part.startswith(("var(", "unresolved(", "calc(")) or part == "/":
                            continue
                        if part.endswith("%"):
                            if max(allowed_radius) < 999:
                                warns.append(f"{loc}  角丸 {part}(円形)。プロファイルに 999 がない")
                            continue
                        px = to_px(part)
                        if px is None:
                            continue
                        if not any(abs(px - r) < 0.5 or (r >= 999 and px >= 100) for r in allowed_radius):
                            errors.append(
                                f"{loc}  角丸 {px:g}px はプロファイル外{via}(許可: {', '.join(f'{r:g}' for r in allowed_radius)})"
                            )

            # anti-slop: 宣言単位
            if prop == "box-shadow" and value != "none":
                shadow_count += 1
                if re.search(r"rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0?\.1\s*\)", value):
                    warns.append(f"{loc}  定番の薄い影 rgba(0,0,0,.1)")
            if "gradient(" in value:
                gradient_count += 1

        # anti-slop: ルール単位
        for entry in rules.values():
            decls = entry["decls"]
            if decls.get("text-transform", "").strip().lower() == "uppercase" and "letter-spacing" in decls:
                warns.append(f"{path.name}:{entry['line']}  全大文字+字間の eyebrow ラベル  [{entry['selector']}]")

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


def check_pages(profile: dict, profile_path, files, tolerance: float):
    """画面ごとの使い分け(screens)を反映してチェックする。HTML ごとにその画面の設定を足し、CSS は一緒に渡す。"""
    pages = [f for f in files if Path(f).suffix.lower() in (".html", ".htm")]
    styles = [f for f in files if f not in pages]
    if not profile.get("screens") or not pages:
        return check(profile, files, tolerance)
    errors, warns = [], []
    for page in pages:
        eff = profile_for_page(profile, profile_path, page)
        e, w = check(eff, styles + [page], tolerance)
        tag = f"(画面: {eff['_screen']})" if eff.get("_screen") else ""
        errors += [x + tag for x in e]
        warns += [x + tag for x in w]
    return errors, warns


def main():
    force_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", help="プロファイル(profile.md か DESIGN.md)。省くとプロジェクトのものを探す")
    ap.add_argument("--tolerance", type=float, default=6.0, help="パレットとみなす色差(CIE76)。既定 6")
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()

    path = Path(args.profile) if args.profile else find_project_profile(args.files[0])
    if path is None:
        print(
            "このプロジェクトのプロファイルが見つかりません(.design-taste/profile.md か DESIGN.md)。"
            "Capture で作るか、--profile で指定してください。",
            file=sys.stderr,
        )
        sys.exit(2)
    profile = load_profile(path)
    errors, warns = check_pages(profile, path, args.files, args.tolerance)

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
