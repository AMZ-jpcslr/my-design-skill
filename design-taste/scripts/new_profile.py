#!/usr/bin/env python3
"""作るもの(Webサイト、ポートフォリオ、README の画像など)専用のプロファイルを作る。

プロファイルは作るものごとに独立している。ある制作物の好みが別の制作物に混ざることはない。
過去に作ったプロファイルを出発点にしたいときは、ひな形として**コピー**する(リンクではないので、
コピーした後に片方を育てても、もう片方は変わらない)。

使い方:
  python new_profile.py                         # 今のフォルダに空のプロファイルを作る
  python new_profile.py --project assets/readme-hero   # そのフォルダ専用のプロファイルを作る
  python new_profile.py --from ../shop/.design-taste/profile.md   # 別のプロジェクトのものをコピーして始める
  python new_profile.py --from-template minimal  # ~/.design-taste/templates/minimal.md をコピーして始める
  python new_profile.py --save-template minimal  # 今のプロジェクトのプロファイルをひな形として保存する
  python new_profile.py --list                   # 保存してあるひな形を一覧する

作る場所: <--project のフォルダ(既定: 今のフォルダ)>/.design-taste/profile.md
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from taste_lib import PROFILE_REL, find_project_profile, force_utf8  # noqa: E402

BLANK = HERE.parent / "templates" / "profile.md"


def templates_dir() -> Path:
    return Path.home() / ".design-taste" / "templates"


def stamp(text: str, origin: str | None) -> str:
    today = date.today().isoformat()
    text = re.sub(r"^updated:.*$", f"updated: {today}", text, count=1, flags=re.M)
    if origin:
        line = f"- {today} | きっかけ: 新しいプロジェクト | 変更: {origin} をひな形としてコピー | 理由: 出発点として流用 | 範囲: 全体"
        if re.search(r"^## 決定ログ\s*$", text, re.M):
            text = text.rstrip() + "\n" + line + "\n"
        else:
            text = text.rstrip() + "\n\n## 決定ログ\n\n" + line + "\n"
    return text


def main():
    force_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--from", dest="from_path", help="コピー元のプロファイル(別プロジェクトの profile.md など)")
    src.add_argument("--from-template", help="~/.design-taste/templates/<名前>.md をコピー元にする")
    src.add_argument("--save-template", metavar="NAME", help="このプロジェクトのプロファイルをひな形として保存する")
    src.add_argument("--list", action="store_true", help="保存してあるひな形を一覧する")
    ap.add_argument("--project", default=".", help="作るもののフォルダ(既定: 今のフォルダ)")
    ap.add_argument("--force", action="store_true", help="既にあっても上書きする")
    args = ap.parse_args()

    if args.list:
        items = sorted(templates_dir().glob("*.md")) if templates_dir().is_dir() else []
        if not items:
            print(f"ひな形はまだありません({templates_dir()})")
        for p in items:
            name = re.search(r'^name:\s*"?([^"\n]*)', p.read_text(encoding="utf-8"), re.M)
            print(f"{p.stem:<20} {name.group(1) if name else ''}")
        return

    target = Path(args.project).resolve() / PROFILE_REL

    if args.save_template:
        found = find_project_profile(args.project)
        if found is None or found.name != "profile.md":
            print(f"{args.project} から使われる profile.md がありません", file=sys.stderr)
            sys.exit(2)
        target = found
        out = templates_dir() / f"{args.save_template}.md"
        if out.exists() and not args.force:
            print(f"{out} は既にあります。上書きするなら --force", file=sys.stderr)
            sys.exit(2)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"ひな形として保存しました: {out}(コピーなので、このプロジェクトとは今後つながりません)")
        return

    if target.exists() and not args.force:
        print(f"{target} は既にあります。プロファイルは育てたものなので、上書きするなら中身を確認してから --force", file=sys.stderr)
        sys.exit(2)

    origin = None
    if args.from_path:
        source = Path(args.from_path)
        origin = str(source)
    elif args.from_template:
        source = templates_dir() / f"{args.from_template}.md"
        origin = f"ひな形「{args.from_template}」"
    else:
        source = BLANK
    if not source.is_file():
        print(f"{source} が見つかりません", file=sys.stderr)
        sys.exit(2)

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(stamp(source.read_text(encoding="utf-8"), origin), encoding="utf-8")
    print(f"作りました: {target}")
    if origin:
        print("コピーなので、ここで育てた内容はコピー元に影響しません")


if __name__ == "__main__":
    main()
