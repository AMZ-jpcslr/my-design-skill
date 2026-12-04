"""design-taste の共通処理: プロファイル読み込み、色の解析と色差計算。

外部ライブラリなしで動くように、YAML はプロファイルで使う範囲だけを解析する。
PyYAML が入っていればそちらを使う。
"""
from __future__ import annotations

import math
import copy
import fnmatch
import re
from pathlib import Path

# ---------------------------------------------------------------- profile


def _strip_comment(line: str) -> str:
    out, quote = [], None
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            out.append(ch)
        elif ch == "#":
            # "#" は色の値として現れるので、空白の直後か行頭のときだけコメント扱い
            if not out or out[-1].isspace():
                break
            out.append(ch)
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _scalar(text: str):
    text = text.strip()
    if text == "":
        return ""
    if text[0] in "\"'" and text[-1] == text[0]:
        return text[1:-1]
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_scalar(p) for p in _split_list(inner)]
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    if text in ("true", "false"):
        return text == "true"
    return text


def _split_list(inner: str):
    parts, buf, quote = [], [], None
    for ch in inner:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch == ",":
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def parse_simple_yaml(text: str) -> dict:
    """トップレベルのキー、1段のネストしたマップ、ブロック/インラインのリストに対応。"""
    root: dict = {}
    current_key = None
    for raw in text.splitlines():
        line = _strip_comment(raw)
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        body = line.strip()
        if indent == 0:
            key, _, value = body.partition(":")
            key = key.strip()
            if value.strip():
                root[key] = _scalar(value)
                current_key = None
            else:
                root[key] = None  # 中身は次の行から
                current_key = key
        elif current_key is not None:
            if body.startswith("- "):
                if not isinstance(root[current_key], list):
                    root[current_key] = []
                root[current_key].append(_scalar(body[2:]))
            else:
                key, _, value = body.partition(":")
                if not isinstance(root[current_key], dict):
                    root[current_key] = {}
                root[current_key][key.strip()] = _scalar(value)
    return root


_KEY_RE = re.compile(r"""^("[^"]*"|'[^']*'|[^:"'][^:]*?)\s*:(?:\s+(.*))?$""")


def _yaml_lines(text: str):
    out = []
    for raw in text.splitlines():
        line = _strip_comment(raw.replace("\t", "  "))
        if line.strip():
            out.append([len(line) - len(line.lstrip()), line.strip()])
    return out


def _tree_scalar(text: str):
    text = text.strip()
    # 引用符なしの {colors.primary}(DESIGN.md のトークン参照)は文字列として扱う
    if re.fullmatch(r"\{[\w.-]+\}", text):
        return text
    return _scalar(text)


def _parse_block(lines, i: int, indent: int):
    if lines[i][1] == "-" or lines[i][1].startswith("- "):
        items = []
        while i < len(lines) and lines[i][0] == indent and (lines[i][1] == "-" or lines[i][1].startswith("- ")):
            item = lines[i][1][1:].strip()
            if not item:
                i += 1
                if i < len(lines) and lines[i][0] > indent:
                    value, i = _parse_block(lines, i, lines[i][0])
                    items.append(value)
                else:
                    items.append(None)
            elif _KEY_RE.match(item) and not item.startswith(("'", '"', "[", "{")):
                # "- key: value" で始まる、マップを要素に持つリスト
                lines[i] = [indent + 2, item]
                value, i = _parse_block(lines, i, indent + 2)
                items.append(value)
            else:
                items.append(_tree_scalar(item))
                i += 1
        return items, i
    result: dict = {}
    while i < len(lines) and lines[i][0] == indent and not lines[i][1].startswith("- "):
        m = _KEY_RE.match(lines[i][1])
        if not m:
            i += 1
            continue
        key = m.group(1).strip().strip("\"'")
        value = m.group(2)
        i += 1
        if value is not None and value.strip():
            result[key] = _tree_scalar(value)
        elif i < len(lines) and (lines[i][0] > indent or (lines[i][0] == indent and lines[i][1].startswith("- "))):
            result[key], i = _parse_block(lines, i, lines[i][0])
        else:
            result[key] = None
    return result, i


def parse_yaml_tree(text: str) -> dict:
    """入れ子のマップ・リスト・インラインリストに対応した、最小限の YAML 解析。

    PyYAML が入っていればそちらを使う。DESIGN.md の typography / components のような2段以上の入れ子も読める。
    """
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text)
        return data if isinstance(data, dict) else {}
    except ImportError:
        pass
    lines = _yaml_lines(text)
    if not lines:
        return {}
    data, _ = _parse_block(lines, 0, lines[0][0])
    return data if isinstance(data, dict) else {}


def force_utf8() -> None:
    """標準出力と標準エラーを UTF-8 にする。

    Windows の日本語環境では既定が cp932 になり、日本語の出力を UTF-8 として読む側(テストやフック)で文字化けや
    デコードエラーになるため、各スクリプトの最初に呼ぶ。
    """
    import sys

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass


def is_design_md(path: str | Path, text: str | None = None) -> bool:
    """Google の DESIGN.md 形式かどうか。ファイル名か、中身(axes がなく typography / rounded / components がある)で判定。"""
    path = Path(path)
    if path.name.lower() == "design.md":
        return True
    text = text if text is not None else path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
    if not m:
        return bool(re.search(r"^```ya?ml\s*$", text, re.M))
    head = m.group(1)
    has = lambda key: re.search(rf"^{key}\s*:", head, re.M) is not None  # noqa: E731
    return not has("axes") and any(has(k) for k in ("typography", "rounded", "components"))


def load_profile(path: str | Path) -> dict:
    text = Path(path).read_text(encoding="utf-8")
    if is_design_md(path, text):
        # DESIGN.md はその場で Taste Profile の形に変換して使う(ファイルは書き換えない)
        from design_md import design_to_profile, read_design_md

        tokens, body = read_design_md(text)
        data, _body, _notes = design_to_profile(tokens, body)
        return _normalize(data)
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        raise ValueError(f"{path}: 先頭に --- で囲んだ設定ブロックがありません")
    data = parse_yaml_tree(m.group(1))
    return _normalize(data)


def _normalize(data: dict) -> dict:
    for key in ("colors", "fonts", "axes", "axes_range"):
        if not isinstance(data.get(key), dict):
            data[key] = {}
    for key in ("radius", "spacing", "banned_patterns"):
        if not isinstance(data.get(key), list):
            data[key] = []
    return data


PROFILE_REL = Path(".design-taste") / "profile.md"


def find_project_profile(start: str | Path) -> Path | None:
    """そのプロジェクトのプロファイルを1つだけ返す。プロジェクト同士、また個人のファイルとは混ぜない。

    作業中のフォルダから上にたどり、いちばん近いフォルダの
    1. .design-taste/profile.md
    2. なければ DESIGN.md
    を返す。.git のあるフォルダ(リポジトリのルート)より上と、ホームフォルダには出ない(~/.design-taste/ は読まない)。
    """
    p = Path(start).resolve()
    if p.is_file() or not p.exists():
        p = p.parent
    home = Path.home().resolve()
    for d in [p, *p.parents]:
        if d == home or d == d.parent:
            return None
        for cand in (d / PROFILE_REL, d / "DESIGN.md"):
            if cand.is_file():
                return cand
        if (d / ".git").exists():
            return None  # リポジトリの外には出ない
    return None


def project_root_of(profile_path: str | Path) -> Path:
    """プロファイルが属するフォルダ(.design-taste/profile.md なら その親の親、DESIGN.md なら その親)。"""
    p = Path(profile_path).resolve()
    return p.parent.parent if p.parent.name == ".design-taste" else p.parent


def screen_for(profile: dict, profile_path: str | Path | None, page: str | Path):
    """page が当てはまる「画面ごとの使い分け」を (名前, 設定) で返す。なければ (None, None)。

    プロファイルの screens は {名前: {match: [glob, ...], axes: {...}, colors: {...}, fonts: {...},
    radius: [...], banned_patterns: [...], allow_patterns: [...], note: "..."}}。
    match はプロファイルのフォルダからの相対パスの glob(例: "works/*.html", "contact.html")。最初に当たったものを使う。
    """
    screens = profile.get("screens")
    if not isinstance(screens, dict) or profile_path is None:
        return None, None
    root = project_root_of(profile_path)
    try:
        rel = Path(page).resolve().relative_to(root).as_posix()
    except ValueError:
        rel = Path(page).name
    # gate.py が比較用に書き出す修正前の一時ファイル(.dt-before-<名前>)も、元のファイルとして扱う
    rel = re.sub(r"(^|/)\.dt-before-", r"\1", rel)
    for name, cfg in screens.items():
        if not isinstance(cfg, dict):
            continue
        pats = cfg.get("match") or []
        if isinstance(pats, str):
            pats = [pats]
        if any(fnmatch.fnmatch(rel, str(pat)) or fnmatch.fnmatch(Path(rel).name, str(pat)) for pat in pats):
            return name, cfg
    return None, None


def profile_for_page(profile: dict, profile_path: str | Path | None, page: str | Path) -> dict:
    """全体ルールに、その画面の使い分けを足したプロファイルを返す(元の dict は変えない)。

    同じ1枚のプロファイルの中の節なので、別のプロファイルを重ねることにはならない。
    足せるのは軸の値・色・書体・角丸・禁止パターンの追加と、allow_patterns による禁止パターンの解除。
    """
    name, cfg = screen_for(profile, profile_path, page)
    if not name:
        return profile
    out = copy.deepcopy(profile)
    out["_screen"] = name
    for key in ("axes", "colors", "fonts"):
        if isinstance(cfg.get(key), dict):
            out.setdefault(key, {}).update(cfg[key])
    for key in ("radius", "banned_patterns"):
        if isinstance(cfg.get(key), list):
            out[key] = list(dict.fromkeys(list(out.get(key) or []) + cfg[key]))
    allow = cfg.get("allow_patterns") or []
    if allow:
        out["banned_patterns"] = [b for b in out.get("banned_patterns") or [] if b not in allow]
    return out


def merge_profiles(*profiles: dict) -> dict:
    """後ろのプロファイルほど優先。マップはキー単位、リストは空でなければ置き換え。"""
    merged: dict = {}
    for prof in profiles:
        for key, value in prof.items():
            if isinstance(value, dict):
                merged.setdefault(key, {})
                merged[key].update({k: v for k, v in value.items() if v not in ("", None)})
            elif isinstance(value, list):
                if value:
                    merged[key] = value
                else:
                    merged.setdefault(key, [])
            elif value not in ("", None):
                merged[key] = value
    return merged


# ---------------------------------------------------------------- color

NAMED = {
    "white": (255, 255, 255),
    "black": (0, 0, 0),
    "red": (255, 0, 0),
    "blue": (0, 0, 255),
    "green": (0, 128, 0),
    "gray": (128, 128, 128),
    "grey": (128, 128, 128),
    "purple": (128, 0, 128),
    "orange": (255, 165, 0),
}
IGNORED_COLOR_WORDS = {"transparent", "currentcolor", "inherit", "initial", "unset", "none"}

COLOR_RE = re.compile(
    r"#[0-9a-fA-F]{3,8}\b"
    r"|rgba?\([^)]*\)"
    r"|hsla?\([^)]*\)"
    r"|\b(?:" + "|".join(NAMED) + r")\b",
    re.I,
)


def parse_color(token: str):
    """色の文字列を (r, g, b, a) にする。解釈できなければ None。"""
    t = token.strip().lower()
    if t in NAMED:
        return (*NAMED[t], 1.0)
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return None
        r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return (r, g, b, a)
    m = re.match(r"(rgba?|hsla?)\((.*)\)", t)
    if not m:
        return None
    parts = [p for p in re.split(r"[\s,/]+", m.group(2).strip()) if p]
    if len(parts) < 3:
        return None

    def num(p, scale=1.0):
        return float(p[:-1]) / 100 * scale if p.endswith("%") else float(p)

    try:
        alpha = num(parts[3], 1.0) if len(parts) > 3 else 1.0
        if m.group(1).startswith("rgb"):
            r, g, b = (num(p, 255) for p in parts[:3])
        else:
            h = float(parts[0].rstrip("deg")) % 360
            s, l = num(parts[1], 1.0), num(parts[2], 1.0)
            s = s / 100 if s > 1 else s
            l = l / 100 if l > 1 else l
            c = (1 - abs(2 * l - 1)) * s
            x = c * (1 - abs((h / 60) % 2 - 1))
            mm = l - c / 2
            seg = int(h // 60)
            rp, gp, bp = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][seg]
            r, g, b = ((v + mm) * 255 for v in (rp, gp, bp))
    except ValueError:
        return None
    return (round(r), round(g), round(b), alpha)


def to_hex(rgba) -> str:
    r, g, b, a = rgba
    base = f"#{r:02X}{g:02X}{b:02X}"
    return base if a >= 0.999 else base + f"{round(a * 255):02X}"


def _lab(rgb):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in rgb[:3])
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e(c1, c2) -> float:
    """CIE76 の色差。2.3 で「並べて分かる差」、10 前後で「別の色」。"""
    l1, l2 = _lab(c1), _lab(c2)
    return math.dist(l1, l2)


# ---------------------------------------------------------------- css helpers

STYLE_BLOCK_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)
INLINE_STYLE_RE = re.compile(r"style\s*=\s*\"([^\"]*)\"|style\s*=\s*'([^']*)'", re.I)
RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
DECL_RE = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;]+)")


def css_chunks(path: Path):
    """ファイルから (css_text, ファイル内の開始オフセット) を返す。HTML なら style 要素と style 属性を抜き出す。"""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".html", ".htm", ".vue", ".svelte", ".jsx", ".tsx"):
        for m in STYLE_BLOCK_RE.finditer(text):
            yield text, m.group(1), m.start(1)
        for m in INLINE_STYLE_RE.finditer(text):
            body = m.group(1) or m.group(2) or ""
            start = m.start(1) if m.group(1) is not None else m.start(2)
            yield text, "x{" + body + "}", start - 2
    else:
        yield text, text, 0


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, max(offset, 0)) + 1


def iter_declarations(path: Path, with_rule: bool = False):
    """(selector, property, value, line) を順に返す。

    with_rule=True のときは末尾にルールの識別子(ファイル内の開始オフセット)を足した5要素を返す。
    同じルールの宣言を束ねるときは行番号ではなくこれを使う(複数行の CSS では宣言ごとに行が違うため)。
    """
    for full, css, base in css_chunks(path):
        css_nc = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), css, flags=re.S)
        for rule in RULE_RE.finditer(css_nc):
            selector = rule.group(1).strip().split("\n")[-1].strip()
            rule_id = base + rule.start(2)
            for decl in DECL_RE.finditer(rule.group(2)):
                offset = base + rule.start(2) + decl.start()
                item = (selector, decl.group(1).lower(), decl.group(2).strip(), line_of(full, offset))
                yield (*item, rule_id) if with_rule else item


# ---------------------------------------------------------------- css variables

VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*([^()]*(?:\([^()]*\)[^()]*)*))?\)")
MAX_VARIANTS = 16


def collect_custom_properties(paths) -> dict:
    """全ファイルの CSS 変数の定義を {名前: [値, ...]} で集める。

    ダークモードやメディアクエリで再定義されることがあるので、値は全部残す。
    """
    props: dict[str, list[str]] = {}
    for p in paths:
        for _sel, prop, value, _line in iter_declarations(Path(p)):
            if prop.startswith("--"):
                vals = props.setdefault(prop, [])
                if value not in vals:
                    vals.append(value)
    return props


def resolve_vars(value: str, props: dict, _depth: int = 0) -> list[str]:
    """value の中の var(--x) を定義で置き換えた候補を返す。

    定義が複数あれば候補も複数になる。定義がなくフォールバックもない var() はそのまま残す
    (呼び出し側で「解決できなかった」として扱う)。
    """
    m = VAR_RE.search(value)
    if not m or _depth > 10:
        return [value]
    name, fallback = m.group(1), m.group(2)
    candidates = props.get(name) or ([fallback.strip()] if fallback else [m.group(0).replace("var(", "unresolved(", 1)])
    out: list[str] = []
    for cand in candidates:
        replaced = value[: m.start()] + cand + value[m.end() :]
        for r in resolve_vars(replaced, props, _depth + 1):
            if r not in out:
                out.append(r)
            if len(out) >= MAX_VARIANTS:
                return out
    return out


# ---------------------------------------------------------------- fallback fonts

# 書体スタックの2番目以降に置かれる OS 標準書体。プロファイルの書体が読み込めないときの保険なので、
# フォールバック位置にある限りプロファイル違反にしない(先頭に置いたら通常どおり判定する)。
SYSTEM_FALLBACK_FONTS = {
    # 和文(macOS / iOS)
    "hiragino sans", "hiragino kaku gothic pron", "hiragino kaku gothic pro", "hiragino mincho pron",
    "hiragino mincho pro", "hiragino maru gothic pron", "ヒラギノ角ゴシック", "ヒラギノ角ゴ pron",
    "ヒラギノ角ゴ pro w3", "ヒラギノ明朝 pron", "ヒラギノ丸ゴ pron",
    # 和文(Windows)
    "yu gothic", "yugothic", "yu gothic ui", "yu mincho", "yumincho", "游ゴシック", "游ゴシック体",
    "游明朝", "游明朝体", "meiryo", "meiryo ui", "メイリオ", "ms pgothic", "ｍｓ ｐゴシック", "ms gothic",
    "ms pmincho", "ｍｓ ｐ明朝", "ms mincho",
    # 和文(Android / Linux)
    "noto sans cjk jp", "noto serif cjk jp", "source han sans", "source han serif", "droid sans japanese",
    # 欧文・絵文字
    "segoe ui", "helvetica neue", "helvetica", "arial", "times new roman", "times", "georgia",
    "roboto", "menlo", "consolas", "monaco", "courier new",
    "apple color emoji", "segoe ui emoji", "segoe ui symbol", "noto color emoji",
}


GENERIC_FONTS = {
    "serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui",
    "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded", "emoji", "math",
    "-apple-system", "blinkmacsystemfont", "inherit", "initial", "unset",
}


def split_font_stack(value: str):
    value = re.sub(r"!important", "", value)
    return [f.strip().strip("\"'") for f in value.split(",") if f.strip()]


def to_px(value: str):
    m = re.fullmatch(r"(-?\d*\.?\d+)(px|rem|em)?", value.strip())
    if not m:
        return None
    n = float(m.group(1))
    unit = m.group(2) or "px"
    return n * 16 if unit in ("rem", "em") else n
