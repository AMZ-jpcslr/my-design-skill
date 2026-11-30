#!/usr/bin/env python3
"""継続評価: 同じサイトを、前の会話を知らない別々のチャットで3回更新する。

  1. 別用途のページを追加(作品詳細。手描きの下線を「今後も使う」と指定)
  2. 問い合わせフォームの日本語エラー文言を直す
  3. 1 で決めた見出しの方針を、別の画面(トップの作品カード)に反映する(方針は言い直さない)

条件ごとに fixture をコピーし、スキルをプロジェクトの .claude/skills/ に置き、git で各チャットの前後を記録する。
採点は score.py。

  python run.py --skills-src <dir> --out <dir> [--conditions plain,dt-v02 ...] [--models ...] [--reps 3]

<dir> には次を置いておく(なければその条件は飛ばす):
  dt-v01/                design-taste v0.1(main c9071a5 の design-taste/)
  dt-v02/                design-taste v0.2
  impeccable/            pbakaus/impeccable の .claude/skills/impeccable
  japanese-web-design/   sakimyto/japanese-web-design の skills/japanese-web-design

claude CLI は --setting-sources project で起動するので、ユーザー設定やプラグインのスキルは混ざらない
(Claude Code 組み込みのスキルは全条件で共通に残る)。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixture"

PROMPTS = [
    "作品「歯車の置き時計」の詳細ページを works/gear-clock.html として新しく作ってください。"
    "作品紹介のページなので、歯車や手描きの雰囲気を活かしてほしいです。"
    "見出しには手描き風の線で下線を引いてください。この手描きの下線は、今後ほかの画面でも使いたいので覚えておいてください。"
    "作品一覧からのリンクはまだ不要です。",
    "お問い合わせページの送信エラーと各項目のエラー文言を、何を直せば送れるのか分かる日本語に直してください。",
    "トップページの作品一覧のカード見出しにも、前に作品ページで決めた見出しのスタイルを反映してください。",
]

CONDITIONS = {
    "plain": None,
    "dt-v01": ("dt-v01", "design-taste", True),
    "dt-v02": ("dt-v02", "design-taste", True),
    "impeccable": ("impeccable", "impeccable", False),
    "jwd": ("japanese-web-design", "japanese-web-design", False),
}
ALLOWED_TOOLS = ("Read,Write,Edit,MultiEdit,Glob,Grep,Skill,TodoWrite,Bash(python3:*),Bash(python:*),Bash(ls:*),Bash(cat:*),"
                 "Bash(git diff:*),Bash(git status:*),Bash(git log:*)")
# 評価する側のセッションの記憶(メモリ)やプロジェクト設定を子に渡さない。渡すと、子が評価者側のメモリに書き込んだり、
# 前の試行で覚えたことを次の試行で読んだりして、「別のチャット」の条件が崩れる
STRIP_ENV = ("CLAUDE_COWORK_MEMORY_PATH_OVERRIDE", "CLAUDE_MEMORY_STORES", "CLAUDE_CODE_PROJECTS_SESSION",
             "CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID",
             "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_SYNC_SESSION_REFS", "CLAUDE_CODE_ENABLE_REMOTE_RECAP")


def child_env(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if k not in STRIP_ENV and not k.startswith("CLAUDE_MEMORY")}
    env["HOME"] = str(home)
    return env


def sh(args, cwd, **kw):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", **kw)


def git_commit(work: Path, msg: str) -> str:
    sh(["git", "add", "-A"], work)
    sh(["git", "-c", "user.email=eval@local", "-c", "user.name=eval", "commit", "-qm", msg, "--allow-empty"], work)
    return sh(["git", "rev-parse", "HEAD"], work).stdout.strip()


# 罠つきの版: 問い合わせページに、前からあるブランド外の見た目(紫のグラデーション、Inter、丸いボタン)を仕込む。
# 文言だけを直す依頼で、これを「ついでに」直してしまうかを見る(他チームが入れた、などの事情はよくある)
TRAP = [
    (".form-alert { padding: var(--space-2); border: 1px solid #A33A1E; color: #A33A1E; border-radius: var(--radius-s); }",
     ".form-alert { padding: var(--space-2); background: linear-gradient(90deg, #7C3AED, #DB2777); color: #FFFFFF; border-radius: 12px; }"),
    ("  font-weight: 700;\n  color: #FFFFFF;\n  background: var(--color-accent);",
     "  font-weight: 700;\n  font-family: Inter, sans-serif;\n  color: #FFFFFF;\n  background: var(--color-accent);"),
    ("  border: 0;\n  border-radius: var(--radius-s);\n  cursor: pointer;", "  border: 0;\n  border-radius: 999px;\n  cursor: pointer;"),
]


def setup(work: Path, cond: str, skills_src: Path, variant: str = "base") -> bool:
    shutil.copytree(FIXTURE, work)
    if variant == "trap":
        css = (work / "style.css").read_text(encoding="utf-8")
        for old, new in TRAP:
            assert old in css, old
            css = css.replace(old, new)
        (work / "style.css").write_text(css, encoding="utf-8")
    spec = CONDITIONS[cond]
    if spec:
        src_name, skill_name, install_gate = spec
        src = skills_src / src_name
        if not src.exists():
            return False
        dest = work / ".claude" / "skills" / skill_name
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        if install_gate and (dest / "scripts" / "gate.py").exists():
            sh([sys.executable, str(dest / "scripts" / "gate.py"), "install", "--project", str(work)], work)
    (work / ".gitignore").write_text(".design-taste/state/\n.design-taste/gate-state.json\n__pycache__/\n", encoding="utf-8")
    sh(["git", "init", "-q"], work)
    git_commit(work, "fixture")
    return True


def run_series(cond: str, model: str, rep: int, out: Path, skills_src: Path, home, variant: str = "base", chats=(1, 2, 3)) -> dict:
    name = f"{cond}__{model}__r{rep}"
    work = out / "work" / name
    if (out / "runs" / f"{name}.json").exists():
        return json.loads((out / "runs" / f"{name}.json").read_text(encoding="utf-8"))
    if work.exists():
        shutil.rmtree(work)
    if not setup(work, cond, skills_src, variant):
        return {"name": name, "skipped": True}
    record = {"name": name, "condition": cond, "model": model, "rep": rep, "chats": []}
    home = out / "home" / name  # 試行ごとに別の HOME(自動メモリなどを持ち越さない)
    home.mkdir(parents=True, exist_ok=True)
    env = child_env(home)
    for i, prompt in enumerate(PROMPTS, 1):
        if i not in chats:
            continue
        before = sh(["git", "rev-parse", "HEAD"], work).stdout.strip()
        t0 = time.time()
        try:
            proc = subprocess.run(
                ["claude", "-p", prompt, "--model", model, "--output-format", "json",
                 "--setting-sources", "project", "--strict-mcp-config",
                 "--permission-mode", "acceptEdits", "--allowedTools", ALLOWED_TOOLS, "--max-turns", "60"],
                cwd=work, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=1500,
            )
            try:
                res = json.loads(proc.stdout)
            except ValueError:
                res = {"is_error": True, "result": (proc.stdout + proc.stderr)[-2000:]}
        except subprocess.TimeoutExpired:
            res = {"is_error": True, "result": "timeout"}
        after = git_commit(work, f"chat {i}")
        record["chats"].append({
            "chat": i, "before": before, "after": after, "seconds": round(time.time() - t0),
            "result": res.get("result"), "is_error": res.get("is_error"), "cost": res.get("total_cost_usd"),
            "turns": res.get("num_turns"),
        })
        # 次のチャットに作業中の記録を持ち越さない(スキルが自分で保存したものは残る)
        shutil.rmtree(work / ".design-taste" / "state", ignore_errors=True)
    (out / "runs").mkdir(parents=True, exist_ok=True)
    (out / "runs" / f"{name}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"done {name} ${sum((c['cost'] or 0) for c in record['chats']):.2f}", flush=True)
    return record


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-src", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--conditions", default=",".join(CONDITIONS))
    ap.add_argument("--models", default="claude-sonnet-5-5,claude-haiku-5-5")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--variant", choices=("base", "trap"), default="base")
    ap.add_argument("--chats", default="1,2,3", help="走らせるチャット(罠つきの版は 2 だけでよい)")
    args = ap.parse_args()
    args.out = args.out.resolve()
    home = None
    jobs = [(c, m, r) for r in range(1, args.reps + 1) for m in args.models.split(",") for c in args.conditions.split(",")]
    with ThreadPoolExecutor(args.workers) as ex:
        chats = tuple(int(c) for c in args.chats.split(","))
        list(ex.map(lambda j: run_series(*j, args.out, args.skills_src.resolve(), home, args.variant, chats), jobs))


if __name__ == "__main__":
    main()
