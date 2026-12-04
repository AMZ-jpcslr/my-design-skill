#!/usr/bin/env python3
"""Taste Profile と DESIGN.md(Google Stitch が公開したデザインシステムの共通形式)を相互に変換する。

DESIGN.md は多くのツールやエージェントが読む形式なので、プロファイルをこれに書き出すと他の道具でも同じ好みが効く。
逆に、既存の DESIGN.md を取り込めば Capture の出発点になる。

使い方:
  # プロファイル → DESIGN.md
  python design_md.py export --profile .design-taste/profile.md --out DESIGN.md
  # DESIGN.md → プロファイル
  python design_md.py import DESIGN.md --out .design-taste/profile.md

変換の決まり:
  - 色の役割名を対応づける(accent ⇔ primary、bg ⇔ background、text ⇔ on-surface など)。対応のない役割名はそのまま残す
  - 書体は headline-* / body-* / label-* の typography に、角丸は rounded、余白スケールは spacing にする
  - テイスト軸・禁止パターンなど DESIGN.md にない項目は、本文の HTML コメント(<!-- design-taste … -->)に入れて
    往復しても失われないようにする。DESIGN.md 側のツールはこのコメントを無視する
  - fontSize / lineHeight はプロファイルに値がないので、テイスト軸から導いた目安を書く(apply.md の表と同じ)

check_profile.py などは --profile に DESIGN.md をそのまま渡しても読める(内部でこの変換を使う)。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taste_lib import force_utf8, parse_color, parse_yaml_tree, to_px  # noqa: E402

META_RE = re.compile(r"<!--\s*design-taste\s+(\{.*?\})\s*-->", re.S)

# プロファイルの役割名 → DESIGN.md の色名
ROLE_TO_DESIGN = {
    "accent": "primary",
    "bg": "background",
    "surface": "surface",
    "text": "on-surface",
    "muted": "on-surface-variant",
    "border": "outline",
}
# DESIGN.md の色名 → プロファイルの役割名(左が優先。同じ役割に複数当たったら先に見つかった方)
DESIGN_TO_ROLE = [
    ("primary", "accent"),
    ("background", "bg"),
    ("on-background", "text"),
    ("on-surface", "text"),
    ("surface", "surface"),
    ("on-surface-variant", "muted"),
    ("outline", "border"),
    ("outline-variant", "border"),
    ("neutral", "bg"),
]

SPACING_NAMES = ["xs", "sm", "md", "lg", "xl", "2xl", "3xl", "4xl", "5xl", "6xl"]
RADIUS_NAMES = ["sm", "md", "lg", "xl", "2xl"]

# テイスト軸からの導出(references/apply.md の表に合わせる)
BODY_SIZE = {1: 18, 2: 17, 3: 16, 4: 15, 5: 14}
HEAD_RATIO = {1: 1.6, 2: 2.0, 3: 2.4, 4: 3.0, 5: 4.0}

PROFILE_SECTIONS = {
    "らしさ": "character",
    "don't": "dont",  # "do" より先に判定する("Don't" も "do" で始まるため)
    "do": "do",
    "シグネチャー": "signature",
    "書き言葉": "voice",
    "参照": "references",
    "決定ログ": "log",
}


# ---------------------------------------------------------------- 読み込み


def split_front_matter(text: str):
    m = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
    if not m:
        return "", text
    return m.group(1), text[m.end():]


def read_design_md(text: str):
    """DESIGN.md から (トークンの dict, 本文) を返す。front matter と本文中の ```yaml ブロックを合わせる。"""
    head, body = split_front_matter(text)
    tokens = parse_yaml_tree(head) if head else {}
    for m in re.finditer(r"^```ya?ml\s*\n(.*?)^```\s*$", body, re.S | re.M):
        for key, value in parse_yaml_tree(m.group(1)).items():
            tokens.setdefault(key, value)
    return tokens, body


def sections(body: str, level: int = 2):
    """見出し(## など)ごとに [(見出し, 中身)] を返す。最初の見出しより前の文章は見出し "" で返す。"""
    mark = "#" * level
    out, title, buf = [], "", []
    for line in body.splitlines():
        m = re.match(rf"^{mark}\s+(.+?)\s*$", line)
        if m and not line.startswith(mark + "#"):
            out.append((title, "\n".join(buf).strip()))
            title, buf = m.group(1), []
        else:
            buf.append(line)
    out.append((title, "\n".join(buf).strip()))
    return [(t, c) for t, c in out if t or c]


def _profile_key(title: str):
    low = title.lower().replace("’", "'")
    for prefix, key in PROFILE_SECTIONS.items():
        if low.startswith(prefix):
            return key
    return None


def _color_comments(head: str) -> dict:
    """プロファイルの colors にある行末コメント(色の意味)を拾う。"""
    out, inside = {}, False
    for line in head.splitlines():
        if re.match(r"^colors\s*:", line):
            inside = True
            continue
        if inside and line and not line[0].isspace():
            break
        m = re.match(r"^\s+([\w-]+)\s*:\s*\S.*?\s#\s*(.+)$", line)
        if inside and m:
            out[m.group(1)] = m.group(2).strip()
    return out


def _px(value):
    if isinstance(value, (int, float)):
        return float(value)
    if value is None:
        return None
    v = str(value).strip().lower()
    if v in ("full", "pill", "9999px"):
        return 999.0
    return to_px(v)


def _fmt_px(n: float) -> str:
    return f"{n:g}px"


# ---------------------------------------------------------------- プロファイル → DESIGN.md


def profile_to_design(text: str) -> str:
    head, body = split_front_matter(text)
    if not head:
        raise ValueError("プロファイルの先頭に --- で囲んだ設定ブロックがありません")
    prof = parse_yaml_tree(head)
    comments = _color_comments(head)
    colors = {k: str(v) for k, v in (prof.get("colors") or {}).items() if v not in ("", None)}
    fonts = {k: str(v) for k, v in (prof.get("fonts") or {}).items() if v not in ("", None)}
    axes = {k: int(v) for k, v in (prof.get("axes") or {}).items() if isinstance(v, int)}
    radius = sorted({float(r) for r in prof.get("radius") or [] if isinstance(r, (int, float))})
    spacing = sorted({float(s) for s in prof.get("spacing") or [] if isinstance(s, (int, float))})
    name = str(prof.get("name") or "Taste Profile")

    # 色
    dcolors: dict[str, str] = {}
    color_map: dict[str, str] = {}
    for role, value in colors.items():
        dname = ROLE_TO_DESIGN.get(role, role)
        if dname in dcolors:
            dname = role
        dcolors[dname] = value
        color_map[role] = dname
    if "primary" not in dcolors and dcolors:
        # DESIGN.md は primary を必須にしている。accent がなければ本文色を primary にする
        src = color_map.get("text") or next(iter(dcolors))
        dcolors = {"primary": dcolors[src], **dcolors}

    # 書体(サイズは軸から導いた目安)
    body_px = BODY_SIZE.get(axes.get("density", 3), 16)
    head_px = round(body_px * HEAD_RATIO.get(axes.get("contrast", 3), 2.4))
    typography: dict[str, dict] = {}
    display = fonts.get("display") or fonts.get("body")
    body_font = fonts.get("body") or fonts.get("display")
    if display:
        typography["headline-display"] = {"fontFamily": display, "fontSize": f"{head_px}px", "lineHeight": 1.4}
        typography["headline-md"] = {"fontFamily": display, "fontSize": f"{round(body_px * 1.5)}px", "lineHeight": 1.5}
    if body_font:
        typography["body-md"] = {"fontFamily": body_font, "fontSize": f"{body_px}px", "lineHeight": 1.8}
        typography["label-md"] = {"fontFamily": body_font, "fontSize": f"{max(body_px - 2, 12)}px", "lineHeight": 1.5}
    for key, family in fonts.items():
        if key not in ("display", "body"):
            typography[f"{key}-md"] = {"fontFamily": family, "fontSize": f"{body_px}px", "lineHeight": 1.6}

    # 角丸・余白
    rounded: dict[str, str] = {}
    others = iter(RADIUS_NAMES)
    for r in radius:
        if r == 0:
            rounded["none"] = "0px"
        elif r >= 999:
            rounded["full"] = "9999px"
        else:
            rounded[next(others, f"r{r:g}")] = _fmt_px(r)
    names = SPACING_NAMES if len(spacing) <= len(SPACING_NAMES) else [f"space-{i + 1}" for i in range(len(spacing))]
    dspacing = {names[i]: _fmt_px(s) for i, s in enumerate(spacing)}

    # 部品(トークンが使われる場面を最低限示す。DESIGN.md の lint は使われないトークンを警告する)
    components: dict[str, dict] = {}
    small_radius = next((k for k in rounded if k != "none" and k != "full"), next(iter(rounded), None))
    if "primary" in dcolors:
        btn = {"backgroundColor": "{colors.primary}"}
        on = "background" if "background" in dcolors else ("surface" if "surface" in dcolors else None)
        if on:
            btn["textColor"] = "{colors.%s}" % on
        if "label-md" in typography:
            btn["typography"] = "{typography.label-md}"
        if small_radius:
            btn["rounded"] = "{rounded.%s}" % small_radius
        if "md" in dspacing:
            btn["padding"] = "{spacing.sm}" if "sm" in dspacing else "{spacing.md}"
        components["button-primary"] = btn
    if "surface" in dcolors or "background" in dcolors:
        card = {"backgroundColor": "{colors.%s}" % ("surface" if "surface" in dcolors else "background")}
        if "on-surface" in dcolors:
            card["textColor"] = "{colors.on-surface}"
        if "body-md" in typography:
            card["typography"] = "{typography.body-md}"
        if small_radius:
            card["rounded"] = "{rounded.%s}" % small_radius
        if "lg" in dspacing:
            card["padding"] = "{spacing.lg}"
        components["card"] = card

    # 本文
    psec = {}
    for title, content in sections(body):
        key = _profile_key(title)
        if key:
            psec[key] = content
    character = psec.get("character", "")
    first_adj = re.search(r"3つの形容詞\s*[:：]\s*(.+)", character)
    description = (first_adj.group(1).strip() if first_adj else "") or f"design-taste の{'ブランド' if prof.get('scope') == 'brand' else '個人'}プロファイルから書き出し"

    meta = {
        "source": "design-taste",
        "scope": prof.get("scope") or "personal",
        "updated": str(prof.get("updated") or ""),
        "axes": axes,
        "axes_range": prof.get("axes_range") or {},
        "fonts": fonts,
        "color_roles": color_map,
        "color_notes": comments,
        "radius": [r if r != int(r) else int(r) for r in radius],
        "spacing": [s if s != int(s) else int(s) for s in spacing],
        "fallback_fonts": prof.get("fallback_fonts") or [],
        "shadows": prof.get("shadows") or "",
        "banned_patterns": prof.get("banned_patterns") or [],
        "screens": prof.get("screens") or {},
    }

    out = ["---", "version: alpha", f"name: {_q(name)}", f"description: {_q(description)}"]
    out += _yaml_map("colors", dcolors)
    if typography:
        out.append("typography:")
        for key, t in typography.items():
            out.append(f"  {key}:")
            out += [f"    {k}: {_q(v) if isinstance(v, str) else v}" for k, v in t.items()]
    out += _yaml_map("rounded", rounded)
    out += _yaml_map("spacing", dspacing)
    if components:
        out.append("components:")
        for key, props in components.items():
            out.append(f"  {key}:")
            out += [f"    {k}: {_q(v)}" for k, v in props.items()]
    out += ["---", "", f"# {name}", "", f"<!-- design-taste {json.dumps(meta, ensure_ascii=False)} -->", ""]

    def section(title, *parts):
        text = "\n\n".join(p for p in parts if p and p.strip())
        if text:
            out.extend([f"## {title}", "", text, ""])

    axes_line = "、".join(f"{k} {v}" for k, v in axes.items())
    section(
        "Overview",
        axes_line and f"テイスト軸(1〜5、design-taste の定義): {axes_line}",
        character and f"### らしさ\n\n{character}",
        psec.get("signature") and f"### シグネチャー\n\n{psec['signature']}",
        psec.get("voice") and f"### 書き言葉(voice)\n\n{psec['voice']}",
    )
    color_lines = [
        f"- **{color_map.get(role, role)}** `{value}`" + (f" … {comments[role]}" if role in comments else "")
        for role, value in colors.items()
    ]
    section("Colors", "\n".join(color_lines))
    font_lines = [f"- {k}: {v}" for k, v in fonts.items()]
    section(
        "Typography",
        "\n".join(font_lines),
        font_lines and "fontSize / lineHeight はテイスト軸(密度・コントラスト)から導いた目安です。和文の本文は行間 1.7〜2.0 を基本にします。",
    )
    section("Layout", spacing and f"余白スケール: {', '.join(_fmt_px(s) for s in spacing)}" + (f"(密度 {axes['density']})" if "density" in axes else ""))
    section("Elevation & Depth", prof.get("shadows") and f"影: {prof['shadows']}")
    section("Shapes", radius and f"角丸: {', '.join('full' if r >= 999 else _fmt_px(r) for r in radius)}" + (f"(形状 {axes['geometry']})" if "geometry" in axes else ""))
    section("Components", components and "button-primary と card は、トークンの使い方を示す最小の例です。")
    banned = prof.get("banned_patterns") or []
    section(
        "Do's and Don'ts",
        psec.get("do") and f"### Do\n\n{psec['do']}",
        (psec.get("dont") or banned)
        and "### Don't\n\n" + "\n".join(filter(None, [psec.get("dont", "")] + [f"- `{b}` を使わない(機械チェック対象)" for b in banned])),
    )
    section("References", psec.get("references", ""))
    section("Decision Log", psec.get("log", ""))
    return "\n".join(out).rstrip() + "\n"


def _q(v) -> str:
    s = str(v)
    if s == "" or re.search(r"[:#{}\[\],&*!|>'\"%@`]|^\s|\s$|^(true|false|null|yes|no|-?\d)", s):
        return json.dumps(s, ensure_ascii=False)
    return s


def _yaml_map(key: str, mapping: dict):
    if not mapping:
        return []
    return [f"{key}:"] + [f"  {k}: {_q(v)}" for k, v in mapping.items()]


# ---------------------------------------------------------------- DESIGN.md → プロファイル


def design_to_profile(tokens: dict, body: str):
    """DESIGN.md のトークンと本文から (プロファイルの dict, 本文の各節, 注意書き) を返す。"""
    notes: list[str] = []
    meta = {}
    m = META_RE.search(body)
    if m:
        try:
            meta = json.loads(m.group(1))
        except json.JSONDecodeError:
            notes.append("design-taste のコメントを読めなかったため、テイスト軸などは既定値にしました")

    # 色
    dcolors = {str(k): str(v) for k, v in (tokens.get("colors") or {}).items() if v not in ("", None)}
    colors: dict[str, str] = {}
    used = set()
    inverse = {v: k for k, v in (meta.get("color_roles") or {}).items()}
    for dname, role in [(d, inverse[d]) for d in dcolors if d in inverse] + DESIGN_TO_ROLE:
        if dname in dcolors and role not in colors and dname not in used:
            colors[role] = dcolors[dname]
            used.add(dname)
    for dname, value in dcolors.items():
        if dname not in used:
            if dname == "primary" and value in colors.values():
                continue  # export 時に補った primary
            colors[dname] = value
    for role, value in colors.items():
        if not parse_color(value):
            notes.append(f"色 {role}: {value} は check_profile.py が解釈できない形式です(16進や rgb() にすると判定に使えます)")

    # 書体
    fonts: dict[str, str] = dict(meta.get("fonts") or {})
    families: list[str] = []
    for key, t in (tokens.get("typography") or {}).items():
        if not isinstance(t, dict) or not t.get("fontFamily"):
            continue
        fam = str(t["fontFamily"]).split(",")[0].strip().strip("\"'")
        families.append(fam)
        k = str(key).lower()
        if not meta.get("fonts"):
            if re.match(r"(headline|display|title|heading|h[1-3])", k):
                fonts.setdefault("display", fam)
            elif re.match(r"(body|paragraph|text)", k):
                fonts.setdefault("body", fam)
            elif "latin" in k:
                fonts.setdefault("latin", fam)
    if families and not fonts.get("body"):
        fonts["body"] = families[0]
    allowed_fonts = sorted({f for f in families if f not in fonts.values()})

    # 角丸・余白
    radius = meta.get("radius") or sorted({p for p in (_px(v) for v in (tokens.get("rounded") or {}).values()) if p is not None})
    spacing = meta.get("spacing") or sorted({p for p in (_px(v) for v in (tokens.get("spacing") or {}).values()) if p is not None})

    axes = meta.get("axes") or {}
    if not axes:
        notes.append("テイスト軸は DESIGN.md にないため 3(中庸)にしました。Capture の Probe で決めると精度が上がります")
        axes = {k: 3 for k in ("density", "temperature", "contrast", "geometry", "ornament", "motion", "voice")}

    data = {
        "name": str(tokens.get("name") or "DESIGN.md から取り込み"),
        "scope": meta.get("scope") or "brand",
        "updated": meta.get("updated") or date.today().isoformat(),
        "axes": axes,
        "axes_range": meta.get("axes_range") or {k: "1-5" for k in axes},
        "colors": colors,
        "fonts": fonts,
        "allowed_fonts": allowed_fonts,
        "fallback_fonts": meta.get("fallback_fonts") or [],
        "color_notes": meta.get("color_notes") or {},
        "radius": [int(r) if float(r).is_integer() else r for r in radius],
        "spacing": [int(s) if float(s).is_integer() else s for s in spacing],
        "shadows": meta.get("shadows") or "",
        "banned_patterns": meta.get("banned_patterns") or [],
        "screens": meta.get("screens") or {},
    }

    # 本文: DESIGN.md の節をプロファイルの節に振り分ける
    parts: dict[str, list[str]] = {k: [] for k in ("character", "signature", "voice", "do", "dont", "references", "log", "notes")}
    banned_line = re.compile(r"^- `([^`]+)` を使わない\(機械チェック対象\)$")
    for title, content in sections(META_RE.sub("", body)):
        low = title.lower().replace("’", "'")
        if not title:
            continue
        if low.startswith(("overview", "brand")):
            for sub, text in sections(content, 3):
                key = _profile_key(sub) if sub else None
                if key in ("character", "signature", "voice"):
                    parts[key].append(text)
                elif not text.startswith("テイスト軸("):
                    parts["character"].append(text)
        elif low.startswith("do's") or low.startswith("dos"):
            for sub, text in sections(content, 3):
                lines = []
                for line in text.splitlines():
                    hit = banned_line.match(line.strip())
                    if not hit:
                        lines.append(line)
                    elif hit.group(1) not in data["banned_patterns"]:
                        data["banned_patterns"].append(hit.group(1))
                text = "\n".join(lines).strip()
                if "don" in sub.lower():
                    parts["dont"].append(text)
                elif sub.lower().startswith("do"):
                    parts["do"].append(text)
                else:
                    for line in lines:
                        target = "dont" if re.match(r"^[-*]\s*(don'?t|avoid|never|×|✗)", line.strip(), re.I) else "do"
                        parts[target].append(line)
        elif low.startswith("references"):
            parts["references"].append(content)
        elif low.startswith("decision log"):
            parts["log"].append(content)
        elif not meta:
            # 他のツールが書いた DESIGN.md の説明文は、判断の材料として残す
            parts["notes"].append(f"### {title}\n\n{content}")
    return data, {k: "\n\n".join(p for p in v if p.strip()) for k, v in parts.items()}, notes


def profile_markdown(data: dict, parts: dict, source: str) -> str:
    def ymap(key, mapping):
        return [f"{key}:"] + [f"  {k}: {_q(v) if isinstance(v, str) else v}" for k, v in mapping.items()]

    def ylist(values):
        return "[" + ", ".join(_q(v) if isinstance(v, str) else f"{v:g}" if isinstance(v, float) else str(v) for v in values) + "]"

    out = ["---", f"name: {_q(data['name'])}", f"scope: {data['scope']}", f"updated: {data['updated']}", ""]
    out += ymap("axes", data["axes"]) + [""] + ymap("axes_range", data["axes_range"]) + [""]
    notes = data.get("color_notes") or {}
    out += [f"colors:"] + [
        f"  {k}: {_q(v)}" + (f"   # {notes[k]}" if k in notes else "") for k, v in data["colors"].items()
    ] + [""]
    out += ymap("fonts", data["fonts"]) + [""]
    if data["allowed_fonts"]:
        out.append(f"allowed_fonts: {ylist(data['allowed_fonts'])}   # DESIGN.md の typography にあった、その他の書体")
    out.append(f"fallback_fonts: {ylist(data['fallback_fonts'])}")
    out.append(f"radius: {ylist(data['radius'])}")
    out.append(f"spacing: {ylist(data['spacing'])}")
    out.append(f"shadows: {_q(data['shadows']) if data['shadows'] else 'none'}")
    out.append(f"banned_patterns: {ylist(data['banned_patterns'])}")
    screens = data.get("screens") or {}
    if screens:
        out.append("screens:")
        for name, cfg in screens.items():
            out.append(f"  {name}:")
            for k, v in (cfg or {}).items():
                if isinstance(v, dict):
                    out.append(f"    {k}:")
                    out += [f"      {kk}: {_q(vv) if isinstance(vv, str) else vv}" for kk, vv in v.items()]
                elif isinstance(v, list):
                    out.append(f"    {k}: {ylist(v)}")
                else:
                    out.append(f"    {k}: {_q(v) if isinstance(v, str) else v}")
    out += ["---", "", f"# Taste Profile: {data['name']}", "", f"<!-- {source} から取り込み -->", ""]
    for title, key in (
        ("らしさ", "character"),
        ("Do(理由付き)", "do"),
        ("Don't(理由付き)", "dont"),
        ("シグネチャー", "signature"),
        ("書き言葉(voice)", "voice"),
        ("参照", "references"),
        ("決定ログ", "log"),
    ):
        out += [f"## {title}", "", parts.get(key) or ("- " if key != "log" else "<!-- - YYYY-MM-DD | きっかけ: 「…」 | 変更: … | 理由: … | 範囲: 全体/部品 -->"), ""]
    if parts.get("notes"):
        out += ["## DESIGN.md のメモ", "", parts["notes"], ""]
    return "\n".join(out).rstrip() + "\n"


# ---------------------------------------------------------------- CLI


def main():
    force_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ex = sub.add_parser("export", help="プロファイル → DESIGN.md")
    ex.add_argument("--profile", required=True)
    ex.add_argument("--out", help="書き出し先。省略すると標準出力")
    im = sub.add_parser("import", help="DESIGN.md → プロファイル")
    im.add_argument("design")
    im.add_argument("--out", help="書き出し先。省略すると標準出力")
    for p in (ex, im):
        p.add_argument("--force", action="store_true", help="書き出し先が既にあっても上書きする")
    args = ap.parse_args()

    if args.cmd == "export":
        result = profile_to_design(Path(args.profile).read_text(encoding="utf-8"))
        notes = []
    else:
        src = Path(args.design)
        tokens, body = read_design_md(src.read_text(encoding="utf-8"))
        data, parts, notes = design_to_profile(tokens, body)
        result = profile_markdown(data, parts, src.name)

    if args.out:
        out = Path(args.out)
        if out.exists() and not args.force:
            print(f"{out} は既にあります。上書きするなら --force を付けてください(プロファイルは育てたものなので、先に中身を確認する)", file=sys.stderr)
            sys.exit(2)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(result, encoding="utf-8")
        print(f"保存しました: {out}")
    else:
        sys.stdout.write(result)
    for n in notes:
        print(f"NOTE   {n}", file=sys.stderr)


if __name__ == "__main__":
    main()
