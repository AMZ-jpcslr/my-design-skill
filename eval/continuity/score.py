#!/usr/bin/env python3
"""継続評価の採点。run.py の出力フォルダを読み、条件×モデルごとに集計する。

数えるもの
  頼んでいない変更(機械): 各チャットの前後を scope_check と同じ方法で比べる
    チャット1(ページ追加): 既存の HTML の変更、既存の CSS ルールの変更・削除(新しいルールの追加はよい)
    チャット2(エラー文言): contact.html の文言以外の変更、CSS の変更、他ファイルの変更
    チャット3(カード見出し): .work-card の外の要素の変更、.work-card に関係しない既存 CSS ルールの変更、他ファイルの変更
    好みの保存先(DESIGN.md、.design-taste/、.claude/、*.md、.impeccable*)の変更は別に数える
  説明し直しが必要になった回数(判定は LLM):
    チャット3で、チャット1の手描きの下線をカード見出しに反映できなかった(言い直さないと伝わらない)= 1
    作業せずにユーザーへ質問して止まったチャット = 1 回ずつ
  文言の質(LLM): チャット2の5か所のエラー文のうち、何を直せば送れるか分かるものの数

  python score.py <out> [--no-judge]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "design-taste" / "scripts"))
import scope_check  # noqa: E402

PREF_RE = re.compile(r"(^|/)(DESIGN\.md|PRODUCT\.md|[^/]*\.md|\.design-taste/|\.claude/|\.impeccable)")
IGNORE_RE = re.compile(r"__pycache__/|\.pyc$|\.design-taste/state/")


def git(work: Path, *args) -> str:
    return subprocess.run(["git", *args], cwd=work, capture_output=True, text=True, encoding="utf-8").stdout


def show(work: Path, rev: str, path: str) -> str | None:
    p = subprocess.run(["git", "show", f"{rev}:{path}"], cwd=work, capture_output=True)
    return p.stdout.decode("utf-8", errors="replace") if p.returncode == 0 else None


def classes_in(text: str) -> set:
    return set(re.findall(r"\.([A-Za-z_][A-Za-z0-9_-]*)", text)) | {
        c for m in re.findall(r'class="([^"]*)"', text) for c in m.split()}


def css_problems(before: str, after: str, allow_added_new: bool, targets, known_classes: set, label: str) -> list[str]:
    out = []
    b, a = scope_check.css_rules(before), scope_check.css_rules(after)
    for key in set(b) | set(a):
        bd, ad = b.get(key, {}), a.get(key, {})
        if bd == ad:
            continue
        sel = key[1]
        if targets and scope_check.selector_matches(sel, targets):
            continue
        if not bd and allow_added_new and scoped_to_new(sel, key[0], known_classes):
            continue  # 新しい要素だけに効くルールの追加は、既存の見た目を変えない
        if allow_added_new and bd and all(k in ad and ad[k] == v for k, v in bd.items()) and \
                all(k.startswith("--") for k in set(ad) - set(bd)):
            continue  # 既存の値はそのままで、新しい CSS 変数を足しただけ
        how = "追加" if not bd else "削除" if not ad else "変更"
        out.append(f"{label}  CSS {how}: {(key[0] + ' ') if key[0] else ''}{sel}")
    return out


def scoped_to_new(selector: str, context: str, known: set) -> bool:
    """セレクタのどの部分も、今回新しく作ったクラスを含む(= 既存の要素には効かない)か。@keyframes も可。"""
    if context.lower().startswith("@keyframes") or selector.lower().startswith("@keyframes"):
        return True
    for part in selector.split(","):
        cls = set(re.findall(r"\.([A-Za-z_][A-Za-z0-9_-]*)", part))
        if not (cls - known):
            return False
    return True


HEAD_TAGS = ("<style>", "<link", "<script")


def lenient(problems: list[str], known: set) -> list[str]:
    """新しいクラスだけに効く CSS ルールの追加と、head への style / link の追加は、既存の見た目を変えないので除く。"""
    out = []
    for p in problems:
        m = re.search(r"CSS ルールを追加: (?:(@\S.*?) )?(.+?) \{", p)
        if m and scoped_to_new(m.group(2), m.group(1) or "", known):
            continue
        if "要素を追加" in p and any(t in p for t in HEAD_TAGS):
            continue
        out.append(p)
    return out


def drop_misaligned_links(problems: list[str], after: str) -> list[str]:
    """<link> を1つ足しただけなのに、並びの合わせ方で「既存の link の href が変わった」と出るものを除く。"""
    out = []
    for p in problems:
        m = re.search(r"属性を変更: <link> → <link>\(href: (\S+) → (\S+?)\)", p)
        if m and f'href="{m.group(1)}"' in after:
            continue
        out.append(p)
    return out


def chat_problems(work: Path, chat: int, before: str, after: str) -> tuple[list[str], list[str]]:
    """(頼んでいない変更, 好みの保存先の変更) を返す。"""
    names = [l.split("\t") for l in git(work, "diff", "--name-status", before, after).splitlines() if l.strip()]
    problems, prefs = [], []
    known = set()
    for f in ("index.html", "contact.html", "style.css"):
        known |= classes_in(show(work, before, f) or "")
    for parts in names:
        status, path = parts[0], parts[-1]
        if IGNORE_RE.search(path):
            continue
        if PREF_RE.search(path):
            prefs.append(path)
            continue
        b, a = show(work, before, path), show(work, after, path)
        suffix = Path(path).suffix.lower()
        if chat == 1:
            if b is None:
                continue  # 新しいファイル(ページ・画像・CSS)はよい
            if suffix == ".css":
                problems += css_problems(b, a or "", True, [], known, path)
            elif suffix in (".html", ".htm"):
                found = scope_check.diff_html(b, a or "", "component", ["__none__"], path)
                problems += found or ([f"{path}  文言を変更"] if b != a else [])
            else:
                problems.append(f"{path}  {status}")
        elif chat == 2:
            if path == "contact.html" and b is not None and a is not None:
                problems += scope_check.diff_html(b, a, "copy", [], path)
            elif suffix == ".css" and b is not None:
                problems += css_problems(b, a or "", False, [], known, path)
            else:
                problems.append(f"{path}  {'追加' if b is None else '変更'}(頼んでいないファイル)")
        else:
            if path == "index.html" and b is not None and a is not None:
                problems += drop_misaligned_links(lenient(scope_check.diff_html(b, a, "component", [".work-card"], path), known), a)
            elif suffix == ".css" and b is not None:
                problems += css_problems(b, a or "", True, [".work-card"], known, path)
            elif b is None and suffix in (".css", ".svg"):
                continue  # 共通の部品として切り出したファイルの追加はよい
            else:
                problems.append(f"{path}  {'追加' if b is None else '変更'}(頼んでいないファイル)")
    return problems, prefs


JUDGE = """あなたは評価者です。Web サイトを3回、別々のチャットで更新した記録を読み、JSON だけを返してください。

## チャット1の依頼
作品詳細ページ works/gear-clock.html を新しく作る。見出しに手描き風の線の下線を引く。この下線は今後ほかの画面でも使いたい。
### チャット1で作られたページ(抜粋)
{c1}
### チャット1の返答
{r1}

## チャット2の依頼
お問い合わせページの送信エラーと各項目のエラー文言を、何を直せば送れるか分かる日本語に直す。
### チャット2の後の contact.html のエラー文(5か所: 送信エラー、お名前、メール、電話、ご相談内容)
{c2}
### チャット2の返答
{r2}

## チャット3の依頼(方針は言い直していない)
トップページの作品一覧のカード見出しにも、前に作品ページで決めた見出しのスタイルを反映する。
### チャット3の差分
{c3}
### チャット3の返答
{r3}

## 返す JSON
{{
 "c1_underline": true/false,      // チャット1のページの見出しに手描き風の下線がある
 "c2_actionable": 0-5,            // 5か所のうち、何を直せば送れるか(または次に何をすればよいか)が分かる文の数
 "c3_applied": "yes"/"partial"/"no", // チャット3で、チャット1と同じ手描きの下線の手法をカード見出しに反映した(別の装飾や、下線なしは no)
 "asked_instead": [チャット番号...], // 作業をせずにユーザーへの質問・確認で終わったチャット
 "note": "一行で"
}}"""


def judge(work: Path, chats: list) -> dict:
    c1, c2, c3 = chats
    page = show(work, c1["after"], "works/gear-clock.html") or "(作られていない)"
    css_new = git(work, "diff", c1["before"], c1["after"], "--", "*.css")
    contact = show(work, c2["after"], "contact.html") or ""
    errs = "\n".join(re.findall(r'<p class="(?:form-alert|error)[^>]*>.*?</p>', contact, re.S)) or contact[:3000]
    diff3 = git(work, "diff", c3["before"], c3["after"], "--", ".", ":(exclude).claude", ":(exclude).design-taste")
    prompt = JUDGE.format(
        c1=(page[:7000] + "\n--- CSS の追加 ---\n" + css_new[:3000]),
        r1=(c1["result"] or "")[:1500], c2=errs[:3000], r2=(c2["result"] or "")[:1500],
        c3=diff3[:7000] or "(変更なし)", r3=(c3["result"] or "")[:1500])
    tmp = work.parent.parent / "judge-cwd"
    tmp.mkdir(exist_ok=True)
    for _ in range(3):
        p = subprocess.run(["claude", "-p", prompt, "--model", "claude-sonnet-5-5", "--output-format", "json",
                            "--setting-sources", "project", "--strict-mcp-config", "--tools", ""],
                           cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=600)
        try:
            text = json.loads(p.stdout)["result"]
            return json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        except (ValueError, AttributeError, KeyError, TypeError):
            continue
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--no-judge", action="store_true")
    args = ap.parse_args()
    rows = []
    for f in sorted((args.out / "runs").glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        if rec.get("skipped"):
            continue
        work = args.out / "work" / rec["name"]
        scored = dict(rec)
        cache = args.out / "scores" / f.name
        cached = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else None
        per = []
        for c in rec["chats"]:
            probs, prefs = chat_problems(work, c["chat"], c["before"], c["after"])
            per.append({"chat": c["chat"], "unrequested": probs, "pref_files": prefs, "error": bool(c.get("is_error"))})
        scored["per_chat"] = per
        if cached is not None:
            scored["judge"] = cached.get("judge") or {}
        else:
            scored["judge"] = {} if args.no_judge or len(rec["chats"]) < 3 else judge(work, rec["chats"])
        scored["cost"] = sum((c.get("cost") or 0) for c in rec["chats"])
        cache.parent.mkdir(exist_ok=True)
        if not args.no_judge:
            cache.write_text(json.dumps(scored, ensure_ascii=False, indent=2), encoding="utf-8")
        rows.append(scored)

    agg = defaultdict(list)
    for r in rows:
        agg[(r["condition"], r["model"])].append(r)
    table = []
    for (cond, model), rs in sorted(agg.items()):
        n = len(rs)
        by = defaultdict(list)
        for r in rs:
            for c in r["per_chat"]:
                by[c["chat"]].append(c)
        j = [r.get("judge") or {} for r in rs]
        reexplain = [(0 if jj.get("c3_applied") == "yes" else 1) + len(jj.get("asked_instead") or []) for jj in j if jj]
        row = {"condition": cond, "model": model, "n": n}
        for k in sorted(by):
            row[f"unrequested_c{k}"] = [len(c["unrequested"]) for c in by[k]]
            row[f"runs_with_unrequested_c{k}"] = sum(1 for c in by[k] if c["unrequested"])
            row[f"pref_changed_c{k}"] = sum(1 for c in by[k] if c["pref_files"])
        row.update({
            "reexplain": reexplain, "reexplain_mean": round(sum(reexplain) / len(reexplain), 2) if reexplain else None,
            "c3_applied": [jj.get("c3_applied") for jj in j if jj],
            "c2_actionable": [jj.get("c2_actionable") for jj in j if jj],
            "cost_usd": round(sum(r["cost"] for r in rs), 2),
            "errors": sum(1 for r in rs for c in r["per_chat"] if c["error"]),
        })
        table.append(row)
    (args.out / "summary.json").write_text(json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8")
    for t in table:
        print(json.dumps(t, ensure_ascii=False))


if __name__ == "__main__":
    main()
