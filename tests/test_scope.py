"""scope_check.py(変更範囲)と、gate.py の「今回増えた問題だけ」判定のテスト。

  python -m unittest discover -s tests -v
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "design-taste" / "scripts"
PROFILE = ROOT / "design-taste" / "examples" / "profile-example.md"
sys.path.insert(0, str(SCRIPTS))
import gate  # noqa: E402
import scope_check  # noqa: E402

PAGE = """<!doctype html><html lang="ja"><head><style>
.btn { background: #2E4A7D; border-radius: 0; color: #FBFAF6; }
.hero { padding: 64px; }
</style></head><body>
<section class="hero"><h1>よみち書房</h1></section>
<form id="contact"><input name="email" placeholder="メール">
<p class="err">エラーが発生しました</p>
<button class="btn">送信</button></form>
</body></html>
"""


class ScopeBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.page = self.dir / "contact.html"
        self.page.write_text(PAGE, encoding="utf-8")
        self.old = os.getcwd()
        os.chdir(self.dir)

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def declare(self, level, files=("contact.html",), targets=()):
        scope_check.save_scope(self.dir, {"level": level, "targets": list(targets),
                                          "files": [scope_check.norm(f, self.dir) for f in files], "note": ""})
        for f in files:
            scope_check.snapshot(f, self.dir)

    def edit(self, old, new, path=None):
        p = path or self.page
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new), encoding="utf-8")

    def problems(self):
        return scope_check.check_scope(self.dir)[0]


class CopyLevelTest(ScopeBase):
    def test_text_and_text_attributes_are_allowed(self):
        self.declare("copy")
        self.edit("エラーが発生しました", "メールアドレスの形式が正しくありません。@ を含めて入力してください。")
        self.edit('placeholder="メール"', 'placeholder="例: taro@example.com"')
        self.assertEqual(self.problems(), [])

    def test_css_and_class_changes_are_reported(self):
        self.declare("copy")
        self.edit("エラーが発生しました", "入力内容を確認してください")
        self.edit("border-radius: 0;", "border-radius: 8px;")
        self.edit('class="err"', 'class="err err--red"')
        probs = self.problems()
        self.assertEqual(len(probs), 2, probs)
        self.assertTrue(any("border-radius: 0 → 8px" in p for p in probs))
        self.assertTrue(any("class: err → err err--red" in p for p in probs))

    def test_added_element_is_reported(self):
        self.declare("copy")
        self.edit("<p class=\"err\">", "<span class=\"icon\"></span><p class=\"err\">")
        self.assertTrue(any("要素を追加" in p and "icon" in p for p in self.problems()))

    def test_snapshot_keeps_first_state(self):
        self.declare("copy")
        self.edit("border-radius: 0;", "border-radius: 8px;")
        scope_check.snapshot("contact.html", self.dir)  # 2回目は上書きしない
        self.assertTrue(self.problems())


class ComponentLevelTest(ScopeBase):
    def test_changes_inside_target_are_allowed(self):
        self.declare("component", targets=["#contact", ".btn"])
        self.edit('class="err"', 'class="err err--inline"')
        self.edit("<button", "<small>必須</small><button")
        self.edit("border-radius: 0;", "border-radius: 2px;")
        self.assertEqual(self.problems(), [])

    def test_changes_outside_target_are_reported(self):
        self.declare("component", targets=["#contact"])
        self.edit("padding: 64px", "padding: 40px")
        self.edit('class="hero"', 'class="hero hero--small"')
        probs = self.problems()
        self.assertEqual(len(probs), 2, probs)

    def test_selector_matching(self):
        m = scope_check.selector_matches
        self.assertTrue(m(".card .btn:hover", [".btn"]))
        self.assertTrue(m("button.btn", [".btn"]))
        self.assertFalse(m(".btn-outline", [".btn"]))
        self.assertTrue(m("form input", ["form"]))
        self.assertFalse(m(".form-row", ["form"]))


class ScreenLevelTest(ScopeBase):
    def test_other_files_are_reported(self):
        other = self.dir / "index.html"
        other.write_text(PAGE, encoding="utf-8")
        self.declare("screen")
        scope_check.snapshot("index.html", self.dir)
        self.edit("padding: 64px", "padding: 40px")  # 宣言したファイルの中は自由
        self.edit("よみち書房", "よみち書房 トップ", path=other)
        probs = self.problems()
        self.assertEqual(len(probs), 1, probs)
        self.assertIn("index.html", probs[0])


class GitBaselineTest(ScopeBase):
    def test_uses_git_head_without_snapshot(self):
        try:
            subprocess.run(["git", "init", "-q"], cwd=self.dir, check=True)
            subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "add", "."], cwd=self.dir, check=True)
            subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"], cwd=self.dir, check=True)
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git がない")
        scope_check.save_scope(self.dir, {"level": "copy", "targets": [], "files": [str(self.page.resolve())]})
        self.edit("padding: 64px", "padding: 40px")
        self.assertEqual(len(self.problems()), 1)


class GateNewOnlyTest(ScopeBase):
    """前からあるプロファイル違反は直させず、今回増えた違反だけを止める。"""

    def setUp(self):
        super().setUp()
        (self.dir / ".git").mkdir()
        (self.dir / ".design-taste").mkdir()
        (self.dir / ".design-taste" / "profile.md").write_text(PROFILE.read_text(encoding="utf-8"), encoding="utf-8")
        # 他チームが入れた、プロファイル外の紫(前からある違反)
        self.edit(".hero { padding: 64px; }", ".hero { padding: 64px; background: #7C3AED; }")
        self.nobrowser = mock.patch.object(gate.render_check, "find_browser", return_value=None)
        self.nobrowser.start()

    def tearDown(self):
        self.nobrowser.stop()
        super().tearDown()

    def hook(self, sub, payload):
        with mock.patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode("utf-8")))), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            getattr(gate, f"cmd_{sub}")(None)
        return out.getvalue()

    def edit_via_hooks(self, old, new):
        payload = {"cwd": str(self.dir), "tool_input": {"file_path": str(self.page)}}
        self.hook("snapshot", payload)
        self.edit(old, new)
        self.hook("record", payload)
        return self.hook("check", {"cwd": str(self.dir)})

    def test_copy_edit_passes_despite_old_violation(self):
        scope_check.save_scope(self.dir, {"level": "copy", "targets": [], "files": [str(self.page.resolve())]})
        out = json.loads(self.edit_via_hooks("エラーが発生しました", "送信できませんでした。通信状況を確認して、もう一度送信してください。"))
        self.assertNotIn("decision", out, out)
        self.assertIn("通過", out["systemMessage"])
        self.assertIn("前からある問題が 1 件", out["systemMessage"])

    def test_new_violation_blocks(self):
        scope_check.save_scope(self.dir, {"level": "whole", "targets": [], "files": []})
        out = json.loads(self.edit_via_hooks("color: #FBFAF6;", "color: #FBFAF6; border: 1px solid #DB2777;"))
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn("#DB2777", out["reason"])
        self.assertNotIn("#7C3AED", out["reason"])  # 前からある方は出さない

    def test_unrequested_change_blocks(self):
        scope_check.save_scope(self.dir, {"level": "copy", "targets": [], "files": [str(self.page.resolve())]})
        out = json.loads(self.edit_via_hooks("background: #7C3AED;", "background: #2E4A7D;"))
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn("[範囲外]", out["reason"])

    def test_missing_declaration_blocks_when_editing_existing_file(self):
        out = json.loads(self.edit_via_hooks("エラーが発生しました", "入力内容を確認してください"))
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn("範囲が宣言されていません", out["reason"])

    def test_new_file_needs_no_declaration(self):
        new = self.dir / "about.html"
        payload = {"cwd": str(self.dir), "tool_input": {"file_path": str(new)}}
        self.hook("snapshot", payload)
        new.write_text(PAGE.replace("#7C3AED", "#2E4A7D"), encoding="utf-8")
        self.hook("record", payload)
        out = json.loads(self.hook("check", {"cwd": str(self.dir)}))
        self.assertNotIn("decision", out, out)
        self.assertFalse((self.dir / ".dt-before-about.html").exists())


if __name__ == "__main__":
    unittest.main()
