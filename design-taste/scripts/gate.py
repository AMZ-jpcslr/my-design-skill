#!/usr/bin/env python3
"""完了ゲート: 作った画面が描画チェックとプロファイルチェックを通るまで、作業を終わらせない。

Claude Code のフック(PostToolUse と Stop)として動かすと、編集した HTML を覚えておき、
Claude が作業を終えようとした時点で次を実行する。エラーがあれば終了を止めて、直すべき点を Claude に返す。

  1. render_check: 複数の幅(既定 360 / 768 / 1280px)で横にはみ出していないか、コントラスト比
  2. check_profile: そのプロジェクトのプロファイル(.design-taste/profile.md、なければ DESIGN.md)への準拠

直しても通らないまま 3 回止めたら、それ以上は止めずに、残った問題をユーザーに表示して終わらせる(無限ループ防止)。

使い方:
  # フックを入れる(プロジェクトの .claude/settings.json に追記。既存の設定は残す)
  python gate.py install
  python gate.py install --user          # ~/.claude/settings.json に入れる(全プロジェクト)
  # フックなしで同じチェックを手で走らせる(Claude.ai などフックがない環境用)
  python gate.py run out.html [style.css ...]
  # フックから呼ばれる(手で使うことはない)
  python gate.py record   # PostToolUse: 編集されたファイルを覚える
  python gate.py check    # Stop: 覚えたファイルをチェックし、エラーなら終了を止める
  python gate.py status | reset

設定(環境変数):
  DESIGN_TASTE_GATE_WIDTHS      はみ出しを見る幅(既定 360,768,1280)
  DESIGN_TASTE_GATE_MAX_ROUNDS  終了を止める最大回数(既定 3)
  DESIGN_TASTE_GATE_OFF=1       ゲートを一時的に無効にする
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from taste_lib import find_project_profile, force_utf8, load_profile  # noqa: E402

import check_profile  # noqa: E402
import render_check  # noqa: E402

PAGE_EXT = {".html", ".htm"}
STYLE_EXT = {".css"}
STATE_NAME = "gate-state.json"
DEFAULT_WIDTHS = "360,768,1280"


# ---------------------------------------------------------------- state


def state_path(cwd: Path) -> Path:
    return cwd / ".design-taste" / STATE_NAME


def load_state(cwd: Path) -> dict:
    try:
        return json.loads(state_path(cwd).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"files": [], "rounds": 0}


def save_state(cwd: Path, state: dict) -> None:
    p = state_path(cwd)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def clear_state(cwd: Path) -> None:
    try:
        state_path(cwd).unlink()
    except OSError:
        pass


def read_hook_input() -> dict:
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- targets


def edited_paths(hook: dict) -> list[str]:
    """フック入力から編集されたファイルのパスを取り出す(Write / Edit / MultiEdit / NotebookEdit)。"""
    ti = hook.get("tool_input") or {}
    paths = [ti.get("file_path") or ti.get("path") or ti.get("notebook_path")]
    for e in ti.get("edits") or []:
        if isinstance(e, dict):
            paths.append(e.get("file_path"))
    return [p for p in paths if p]


def pages_for(files, cwd: Path) -> list[Path]:
    """チェックする HTML を決める。CSS が変わったときは、同じフォルダの HTML を対象にする。"""
    pages: list[Path] = []
    for f in files:
        p = Path(f)
        if not p.is_absolute():
            p = cwd / p
        if not p.exists():
            continue
        if p.suffix.lower() in PAGE_EXT:
            candidates = [p]
        elif p.suffix.lower() in STYLE_EXT:
            candidates = sorted(q for q in p.parent.iterdir() if q.suffix.lower() in PAGE_EXT)[:5]
        else:
            candidates = []
        for c in candidates:
            if c not in pages:
                pages.append(c)
    return pages


def group_by_profile(pages: list[Path], cwd: Path) -> dict:
    """ページを、属するプロジェクトのプロファイルごとに分ける。プロファイルのないページは None に入る。"""
    groups: dict = {}
    for page in pages:
        prof = find_project_profile(page) or find_project_profile(cwd)
        groups.setdefault(prof, []).append(page)
    return groups


def related_styles(pages: list[Path], files) -> list[Path]:
    styles = []
    for f in files:
        p = Path(f)
        if p.suffix.lower() in STYLE_EXT and p.exists() and p not in styles:
            styles.append(p)
    return styles


# ---------------------------------------------------------------- checks


def run_all(pages: list[Path], styles: list[Path], cwd: Path, widths: list[int]):
    """(errors, warns, notes) を返す。notes はチェックできなかった理由など、ユーザーに伝えること。"""
    errors, warns, notes = [], [], []
    if not pages:
        return errors, warns, notes

    browser = render_check.find_browser(None)
    if browser:
        e, w = render_check.run_checks([str(p) for p in pages], browser, widths)
        errors += [f"[描画] {x}" for x in e]
        warns += [f"[描画] {x}" for x in w]
    else:
        notes.append("Chrome / Edge / Chromium が見つからないため、描画チェック(はみ出し・コントラスト)はできませんでした。"
                     "CHROME_PATH を設定するか、スクリーンショットで確認してください。")

    for profile_path, group in group_by_profile(pages, cwd).items():
        if profile_path is None:
            names = "、".join(p.name for p in group)
            notes.append(f"{names} のプロジェクトにはプロファイルがないため、プロファイルのチェックはしていません。")
            continue
        group_styles = [s for s in styles if find_project_profile(s) in (profile_path, None)]
        try:
            prof = load_profile(profile_path)
            e, w = check_profile.check(prof, [str(p) for p in group_styles + group], 6.0)
            errors += [f"[プロファイル] {x}" for x in dict.fromkeys(e)]
            warns += [f"[プロファイル] {x}" for x in dict.fromkeys(w)]
        except (OSError, ValueError) as ex:
            notes.append(f"プロファイル {profile_path} を読めませんでした: {ex}")
    return errors, warns, notes


def widths_from_env() -> list[int]:
    return render_check.parse_widths(os.environ.get("DESIGN_TASTE_GATE_WIDTHS", DEFAULT_WIDTHS))


# ---------------------------------------------------------------- commands


def cmd_record(_args) -> int:
    hook = read_hook_input()
    cwd = Path(hook.get("cwd") or os.getcwd())
    targets = [p for p in edited_paths(hook) if Path(p).suffix.lower() in PAGE_EXT | STYLE_EXT]
    if not targets:
        return 0
    state = load_state(cwd)
    for t in targets:
        t = str((cwd / t) if not Path(t).is_absolute() else Path(t))
        if t not in state["files"]:
            state["files"].append(t)
    save_state(cwd, state)
    return 0


def cmd_check(_args) -> int:
    hook = read_hook_input()
    cwd = Path(hook.get("cwd") or os.getcwd())
    if os.environ.get("DESIGN_TASTE_GATE_OFF") == "1":
        return 0
    state = load_state(cwd)
    if not state.get("files"):
        return 0
    pages = pages_for(state["files"], cwd)
    styles = related_styles(pages, state["files"])
    errors, warns, notes = run_all(pages, styles, cwd, widths_from_env())
    max_rounds = int(os.environ.get("DESIGN_TASTE_GATE_MAX_ROUNDS", "3"))
    names = "、".join(p.name for p in pages)

    if not errors:
        clear_state(cwd)
        msg = f"design-taste: {names} は描画・プロファイルのチェックを通過しました"
        if warns:
            msg += f"(警告 {len(warns)} 件)"
        out = {"systemMessage": msg + ("。" + " ".join(notes) if notes else "")}
        print(json.dumps(out, ensure_ascii=False))
        return 0

    rounds = int(state.get("rounds", 0)) + 1
    if rounds > max_rounds:
        # これ以上止めない。残った問題はユーザーに見せる
        clear_state(cwd)
        listing = "\n".join(errors[:10]) + (f"\n…ほか {len(errors) - 10} 件" if len(errors) > 10 else "")
        out = {"systemMessage": f"design-taste: {max_rounds} 回直しても {len(errors)} 件のエラーが残っています。\n{listing}"}
        print(json.dumps(out, ensure_ascii=False))
        return 0

    state["rounds"] = rounds
    save_state(cwd, state)
    reason = [
        f"design-taste の完了ゲート({rounds}/{max_rounds} 回目): {names} にエラーが {len(errors)} 件あります。"
        "直してから終えてください。プロファイルや DESIGN.md の方が間違っていると考える場合は、勝手に書き換えず、"
        "理由と一緒にユーザーに確認してください。",
        "",
        *errors[:20],
    ]
    if len(errors) > 20:
        reason.append(f"…ほか {len(errors) - 20} 件")
    if warns:
        reason += ["", "警告(必要なら対応):", *warns[:10]]
    reason += notes
    print(json.dumps({"decision": "block", "reason": "\n".join(reason)}, ensure_ascii=False))
    return 0


def cmd_run(args) -> int:
    cwd = Path(os.getcwd())
    pages = pages_for(args.files, cwd)
    styles = related_styles(pages, args.files)
    if not pages:
        print("チェックする HTML がありません", file=sys.stderr)
        return 2
    widths = render_check.parse_widths(args.widths) if args.widths else widths_from_env()
    errors, warns, notes = run_all(pages, styles, cwd, widths)
    for e in errors:
        print(f"ERROR  {e}")
    for w in warns:
        print(f"WARN   {w}")
    for n in notes:
        print(f"NOTE   {n}")
    print(f"\n{len(errors)} 件のエラー、{len(warns)} 件の警告(幅: {', '.join(map(str, widths))}px)")
    return 1 if errors else 0


def cmd_status(_args) -> int:
    state = load_state(Path(os.getcwd()))
    print(json.dumps(state, ensure_ascii=False, indent=2))
    return 0


def cmd_reset(_args) -> int:
    clear_state(Path(os.getcwd()))
    print("ゲートの記録を消しました")
    return 0


def hook_command(sub: str) -> str:
    return f'"{sys.executable}" "{HERE / "gate.py"}" {sub}'


def cmd_install(args) -> int:
    settings = (Path.home() / ".claude" / "settings.json") if args.user else Path(args.project).resolve() / ".claude" / "settings.json"
    try:
        data = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    except ValueError:
        print(f"{settings} を JSON として読めません。手で直してから再実行してください", file=sys.stderr)
        return 2
    hooks = data.setdefault("hooks", {})

    def add(event: str, entry: dict) -> None:
        lst = hooks.setdefault(event, [])
        # 以前に入れた design-taste のゲートは置き換える(スクリプトの場所が変わった場合に備えて)
        lst[:] = [e for e in lst if "gate.py" not in json.dumps(e)]
        lst.append(entry)

    add("PostToolUse", {"matcher": "Write|Edit|MultiEdit", "hooks": [{"type": "command", "command": hook_command("record")}]})
    add("Stop", {"hooks": [{"type": "command", "command": hook_command("check"), "timeout": 300}]})
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"フックを入れました: {settings}")
    if not args.user:
        print("記録ファイル .design-taste/gate-state.json は .gitignore に足しておくとよいです")
    return 0


def main():
    force_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("record").set_defaults(fn=cmd_record)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    r = sub.add_parser("run")
    r.add_argument("files", nargs="+")
    r.add_argument("--widths", help=f"はみ出しを見る幅(既定 {DEFAULT_WIDTHS})")
    r.set_defaults(fn=cmd_run)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    sub.add_parser("reset").set_defaults(fn=cmd_reset)
    i = sub.add_parser("install")
    i.add_argument("--user", action="store_true", help="~/.claude/settings.json に入れる")
    i.add_argument("--project", default=".", help="プロジェクトのフォルダ(既定: 今のフォルダ)")
    i.set_defaults(fn=cmd_install)
    args = ap.parse_args()
    sys.exit(args.fn(args))


if __name__ == "__main__":
    main()
