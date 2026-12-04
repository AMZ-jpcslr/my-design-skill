#!/usr/bin/env python3
"""変更範囲チェック: 頼まれた所だけが変わったかを、修正前と修正後の比較で確かめる。

「ボタンの文言だけ変えて」と言われたのに配置や書体まで変わる、を機械で止めるためのスクリプト。
作業の前に範囲を宣言し、作業の後に比べる。

範囲(--level):
  copy       文言だけ。テキストと、文言の属性(alt / title / placeholder / aria-label / value など)以外は変えない
  component  指定した部品だけ(--target .btn #contact form など)。それ以外の要素・CSS ルールは変えない
  screen     指定したファイル(画面)だけ。中は自由に変えてよい
  whole      全体。範囲のチェックはしない(新しいサイト、全面的な作り直し)

使い方:
  python scope_check.py declare --level copy --files contact.html --note "送信エラーの文言を直す"
  python scope_check.py declare --level component --target .btn --files index.html style.css
  # (Claude Code ならフックが編集前のファイルを自動で控える。手で控えるときは)
  python scope_check.py snapshot contact.html
  # 作業後に比べる。範囲外の変更があれば終了コード 1
  python scope_check.py diff
  python scope_check.py show | clear

修正前の内容は、控え(.design-taste/state/snapshots/)があればそれを、なければ git の HEAD を使う。
どちらもないファイルは「新しく作ったファイル」として扱う。
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taste_lib import force_utf8  # noqa: E402

LEVELS = ("copy", "component", "screen", "whole")
LEVEL_JA = {"copy": "文言だけ", "component": "部品だけ", "screen": "画面(ファイル)だけ", "whole": "全体"}
TEXT_ATTRS = {"alt", "title", "placeholder", "aria-label", "aria-description", "label", "content"}
VALUE_TEXT_INPUTS = {"submit", "button", "reset"}
PAGE_EXT = {".html", ".htm"}
STYLE_EXT = {".css"}


# ---------------------------------------------------------------- state


def state_dir(cwd: Path) -> Path:
    d = cwd / ".design-taste" / "state"
    if not d.exists():
        d.mkdir(parents=True, exist_ok=True)
        # 作業中の記録なので git には入れない(profile.md は入れたいのでフォルダ全体は無視しない)
        (d / ".gitignore").write_text("*\n", encoding="utf-8")
    return d


def scope_path(cwd: Path) -> Path:
    return cwd / ".design-taste" / "state" / "scope.json"


def load_scope(cwd: Path) -> dict | None:
    try:
        return json.loads(scope_path(cwd).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_scope(cwd: Path, scope: dict) -> None:
    state_dir(cwd)
    scope_path(cwd).write_text(json.dumps(scope, ensure_ascii=False, indent=2), encoding="utf-8")


def snap_index_path(cwd: Path) -> Path:
    return cwd / ".design-taste" / "state" / "snapshots.json"


def load_snaps(cwd: Path) -> dict:
    try:
        return json.loads(snap_index_path(cwd).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def norm(p: str | Path, cwd: Path) -> str:
    p = Path(p)
    return str((p if p.is_absolute() else cwd / p).resolve())


def snapshot(path: str | Path, cwd: Path) -> bool:
    """編集前の内容を控える。すでに控えてあれば何もしない(最初の状態を残す)。存在しないファイルは「新規」と記録。"""
    key = norm(path, cwd)
    snaps = load_snaps(cwd)
    if key in snaps:
        return False
    d = state_dir(cwd) / "snapshots"
    d.mkdir(exist_ok=True)
    src = Path(key)
    if src.exists():
        name = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16] + src.suffix
        (d / name).write_bytes(src.read_bytes())
        snaps[key] = name
    else:
        snaps[key] = None
    snap_index_path(cwd).write_text(json.dumps(snaps, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def git_head(path: Path) -> str | None:
    try:
        top = subprocess.run(["git", "-C", str(path.parent), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=10)
        if top.returncode != 0:
            return None
        rel = path.resolve().relative_to(Path(top.stdout.strip()).resolve()).as_posix()
        out = subprocess.run(["git", "-C", top.stdout.strip(), "show", f"HEAD:{rel}"],
                             capture_output=True, timeout=10)
        return out.stdout.decode("utf-8", errors="replace") if out.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def baseline(path: str | Path, cwd: Path) -> tuple[str | None, str]:
    """(修正前の内容, 出どころ) を返す。内容 None は新規ファイル。"""
    key = norm(path, cwd)
    snaps = load_snaps(cwd)
    if key in snaps:
        name = snaps[key]
        if name is None:
            return None, "新規"
        return (state_dir(cwd) / "snapshots" / name).read_text(encoding="utf-8", errors="replace"), "控え"
    head = git_head(Path(key))
    return (head, "git HEAD") if head is not None else (None, "新規")


def clear(cwd: Path) -> None:
    d = cwd / ".design-taste" / "state"
    for name in ("scope.json", "snapshots.json"):
        try:
            (d / name).unlink()
        except OSError:
            pass
    sd = d / "snapshots"
    if sd.exists():
        for f in sd.iterdir():
            try:
                f.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------- parsing


def strip_css_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def css_rules(css: str) -> dict:
    """{(at-rule の文脈, セレクタ): {プロパティ: 値}} を返す。@media の入れ子にも対応する。"""
    css = strip_css_comments(css)
    rules: dict = {}
    stack: list[str] = []
    buf = ""
    i = 0
    while i < len(css):
        ch = css[i]
        if ch == "{":
            head = " ".join(buf.split())
            buf = ""
            if head.startswith("@") and not head.lower().startswith(("@font-face", "@page")):
                stack.append(head)
            else:
                depth, j = 1, i + 1
                while j < len(css) and depth:
                    depth += {"{": 1, "}": -1}.get(css[j], 0)
                    j += 1
                body = css[i + 1:j - 1]
                decls = {}
                for part in body.split(";"):
                    if ":" in part:
                        k, v = part.split(":", 1)
                        decls[k.strip().lower()] = " ".join(v.split())
                key = (" / ".join(stack), head)
                rules.setdefault(key, {}).update(decls)
                i = j
                continue
        elif ch == "}":
            if stack:
                stack.pop()
            buf = ""
        else:
            buf += ch
        i += 1
    return rules


class _Events(HTMLParser):
    """HTML を (種類, 内容, 祖先) の列にする。種類: tag / text / css。祖先は開始タグの列(部品判定用)。"""

    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.events: list[tuple] = []
        self.stack: list[tuple] = []
        self.in_style = False
        self.css = ""

    def _anc(self):
        return tuple(self.stack)

    def handle_starttag(self, tag, attrs):
        attrs = sorted((k, v or "") for k, v in attrs)
        node = (tag, tuple(attrs))
        self.events.append(("tag", node, self._anc()))
        if tag == "style":
            self.in_style, self.css = True, ""
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        attrs = sorted((k, v or "") for k, v in attrs)
        self.events.append(("tag", (tag, tuple(attrs)), self._anc()))

    def handle_endtag(self, tag):
        if tag == "style" and self.in_style:
            self.in_style = False
            self.events.append(("css", self.css, self._anc()))
        for k in range(len(self.stack) - 1, -1, -1):
            if self.stack[k][0] == tag:
                del self.stack[k:]
                break
        self.events.append(("tag", ("/" + tag, ()), self._anc()))

    def handle_data(self, data):
        if self.in_style:
            self.css += data
            return
        t = " ".join(data.split())
        if t:
            self.events.append(("text", t, self._anc()))


def html_events(text: str) -> list[tuple]:
    p = _Events()
    p.feed(text)
    p.close()
    return p.events


def split_attrs(node) -> tuple[tuple, dict]:
    """(見た目・構造に関わる属性, 文言の属性) に分ける。style は前者。"""
    tag, attrs = node
    structural, textual = [], {}
    is_text_input = tag == "input" and dict(attrs).get("type", "").lower() in VALUE_TEXT_INPUTS
    for k, v in attrs:
        if k in TEXT_ATTRS or (k == "value" and (is_text_input or tag in ("button", "option"))):
            textual[k] = v
        else:
            structural.append((k, v))
    return (tag, tuple(structural)), textual


# ---------------------------------------------------------------- matching


SIMPLE_SEL_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9-]*)?((?:[.#][A-Za-z0-9_-]+|\[[^\]]+\])*)$")


def node_matches(node, target: str) -> bool:
    """開始タグ node が単純セレクタ target(div / .btn / #id / form.contact / [data-x] / [name=email])に合うか。"""
    m = SIMPLE_SEL_RE.match(target.strip())
    if not m:
        return False
    tag, attrs = node
    a = dict(attrs)
    if m.group(1) and m.group(1).lower() != tag:
        return False
    for part in re.findall(r"[.#][A-Za-z0-9_-]+|\[[^\]]+\]", m.group(2) or ""):
        if part[0] == ".":
            if part[1:] not in a.get("class", "").split():
                return False
        elif part[0] == "#":
            if a.get("id") != part[1:]:
                return False
        else:
            inner = part[1:-1]
            if "=" in inner:
                k, v = inner.split("=", 1)
                if a.get(k.strip()) != v.strip().strip("\"'"):
                    return False
            elif inner.strip() not in a:
                return False
    return True


def in_targets(node_or_none, ancestors, targets) -> bool:
    chain = list(ancestors) + ([node_or_none] if node_or_none and not node_or_none[0].startswith("/") else [])
    return any(node_matches(n, t) for n in chain for t in targets)


def selector_matches(selector: str, targets) -> bool:
    """CSS ルールのセレクタが部品に関係するか。セレクタのどこかに target が出てくれば関係あり
    (.btn / .btn:hover / .card .btn / .btn span / button.btn など)。"""
    sel = selector.strip()
    for t in targets:
        t = t.strip()
        if not t:
            continue
        # タグ名は他の名前の一部でないこと(.form-row の form は別物)。.class / #id はどこから始まってもよい
        before = r"(?<![A-Za-z0-9_.#-])" if t[0].isalpha() else ""
        if re.search(before + re.escape(t) + r"(?![A-Za-z0-9_-])", sel):
            return True
    return False


# ---------------------------------------------------------------- diff


def describe_node(node) -> str:
    tag, attrs = node
    a = dict(attrs)
    s = f"<{tag}"
    if "id" in a:
        s += f" id={a['id']}"
    if "class" in a:
        s += f" class={a['class']}"
    return s + ">"


def diff_css(before: str, after: str, level: str, targets, label: str) -> list[str]:
    out = []
    b, a = css_rules(before), css_rules(after)
    for key in sorted(set(b) | set(a), key=lambda k: (k[0], k[1])):
        ctx, sel = key
        bd, ad = b.get(key, {}), a.get(key, {})
        if bd == ad:
            continue
        if level == "component" and selector_matches(sel, targets):
            continue
        where = f"{ctx} " if ctx else ""
        props = sorted(p for p in set(bd) | set(ad) if bd.get(p) != ad.get(p))
        detail = "、".join(f"{p}: {bd.get(p, '(なし)')} → {ad.get(p, '(削除)')}" for p in props[:4])
        if len(props) > 4:
            detail += f" ほか {len(props) - 4} 件"
        if not bd:
            out.append(f"{label}  CSS ルールを追加: {where}{sel} {{ {detail} }}")
        elif not ad:
            out.append(f"{label}  CSS ルールを削除: {where}{sel}")
        else:
            out.append(f"{label}  CSS を変更: {where}{sel} … {detail}")
    return out


def diff_html(before: str, after: str, level: str, targets, label: str) -> list[str]:
    out = []
    be_all, ae_all = html_events(before), html_events(after)
    # <style> の中身はまとめて CSS として比べる
    out += diff_css("\n".join(v for k, v, _ in be_all if k == "css"),
                    "\n".join(v for k, v, _ in ae_all if k == "css"), level, targets, label)
    # 文言は比べない(位置合わせにも使わない)。要素の並びはタグ名で合わせ、属性は合った要素同士で比べる
    be = [e for e in be_all if e[0] == "tag"]
    ae = [e for e in ae_all if e[0] == "tag"]
    sm = difflib.SequenceMatcher(None, [e[1][0] for e in be], [e[1][0] for e in ae], autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for (_, bv, banc), (_, av, aanc) in zip(be[i1:i2], ae[j1:j2]):
                if bv == av:
                    continue
                if split_attrs(bv)[0] != split_attrs(av)[0] and not (
                    level == "component" and (in_targets(av, aanc, targets) or in_targets(bv, banc, targets))
                ):
                    out.append(f"{label}  属性を変更: {describe_node(bv)} → {describe_node(av)}{attr_detail(bv, av)}")
            continue
        reported = 0
        for how, (_, val, anc) in [("削除", e) for e in be[i1:i2]] + [("追加", e) for e in ae[j1:j2]]:
            if val[0].startswith("/"):
                continue  # 閉じタグは開始タグと二重に数えない
            if level == "component" and in_targets(val, anc, targets):
                continue
            out.append(f"{label}  要素を{how}: {describe_node(val)}")
            reported += 1
            if reported >= 5:
                break
    return out


def attr_detail(bv, av) -> str:
    b, a = dict(split_attrs(bv)[0][1]), dict(split_attrs(av)[0][1])
    keys = sorted(k for k in set(b) | set(a) if b.get(k) != a.get(k))
    return "(" + "、".join(f"{k}: {b.get(k, '(なし)')!s} → {a.get(k, '(削除)')!s}" for k in keys[:3]) + ")"


def check_scope(cwd: Path, extra_files=()) -> tuple[list[str], list[str], dict | None]:
    """(範囲外の変更, メモ, 宣言) を返す。宣言がなければ ([], [], None)。"""
    scope = load_scope(cwd)
    if scope is None:
        return [], [], None
    level = scope.get("level", "whole")
    targets = scope.get("targets") or []
    declared = {norm(f, cwd) for f in scope.get("files") or []}
    candidates = list(dict.fromkeys(list(declared) + list(load_snaps(cwd)) + [norm(f, cwd) for f in extra_files]))
    problems, notes = [], []
    if level == "whole":
        return problems, notes, scope
    for f in candidates:
        p = Path(f)
        before, src = baseline(p, cwd)
        after = p.read_text(encoding="utf-8", errors="replace") if p.exists() else None
        if before == after:
            continue
        label = p.name
        if declared and f not in declared:
            problems.append(f"{label}  宣言した範囲({', '.join(Path(d).name for d in declared)})の外のファイルが変わった")
            continue
        if level == "screen":
            continue
        if before is None:
            problems.append(f"{label}  新しいファイルを作った(範囲は「{LEVEL_JA[level]}」)")
            continue
        if after is None:
            problems.append(f"{label}  ファイルを削除した(範囲は「{LEVEL_JA[level]}」)")
            continue
        suffix = p.suffix.lower()
        if suffix in STYLE_EXT:
            problems += diff_css(before, after, level, targets, label)
        elif suffix in PAGE_EXT:
            problems += diff_html(before, after, level, targets, label)
        else:
            notes.append(f"{label}  HTML / CSS 以外のファイルは範囲を判定していません(出どころ: {src})")
    return list(dict.fromkeys(problems)), notes, scope


# ---------------------------------------------------------------- commands


def cmd_declare(args) -> int:
    cwd = Path(os.getcwd())
    if args.level == "component" and not args.target:
        print("--level component には --target(部品のセレクタ)が必要です", file=sys.stderr)
        return 2
    scope = {"level": args.level, "targets": args.target or [], "files": [norm(f, cwd) for f in args.files or []],
             "note": args.note or ""}
    save_scope(cwd, scope)
    for f in scope["files"]:
        snapshot(f, cwd)
    t = f"(部品: {', '.join(scope['targets'])})" if scope["targets"] else ""
    files = "、".join(Path(f).name for f in scope["files"]) or "指定なし"
    print(f"範囲を宣言しました: {LEVEL_JA[args.level]}{t} / ファイル: {files}")
    return 0


def cmd_snapshot(args) -> int:
    cwd = Path(os.getcwd())
    for f in args.files:
        snapshot(f, cwd)
    return 0


def cmd_diff(args) -> int:
    cwd = Path(os.getcwd())
    problems, notes, scope = check_scope(cwd, args.files)
    if scope is None:
        print("範囲が宣言されていません。先に `scope_check.py declare` で宣言してください", file=sys.stderr)
        return 2
    for p in problems:
        print(f"ERROR  [範囲外] {p}")
    for n in notes:
        print(f"NOTE   {n}")
    print(f"\n頼まれていない変更: {len(problems)} 件(範囲: {LEVEL_JA[scope['level']]})")
    return 1 if problems else 0


def cmd_show(_args) -> int:
    cwd = Path(os.getcwd())
    print(json.dumps({"scope": load_scope(cwd), "snapshots": load_snaps(cwd)}, ensure_ascii=False, indent=2))
    return 0


def cmd_clear(_args) -> int:
    clear(Path(os.getcwd()))
    print("範囲の宣言と控えを消しました")
    return 0


def main():
    force_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("declare")
    d.add_argument("--level", choices=LEVELS, required=True)
    d.add_argument("--target", nargs="*", help="component のときの部品セレクタ(.btn #contact form.contact など)")
    d.add_argument("--files", nargs="*", help="変えてよいファイル")
    d.add_argument("--note", help="何を頼まれたか(一行)")
    d.set_defaults(fn=cmd_declare)
    s = sub.add_parser("snapshot")
    s.add_argument("files", nargs="+")
    s.set_defaults(fn=cmd_snapshot)
    df = sub.add_parser("diff")
    df.add_argument("files", nargs="*", help="宣言・控え以外にも比べたいファイル")
    df.set_defaults(fn=cmd_diff)
    sub.add_parser("show").set_defaults(fn=cmd_show)
    sub.add_parser("clear").set_defaults(fn=cmd_clear)
    args = ap.parse_args()
    sys.exit(args.fn(args))


if __name__ == "__main__":
    main()
