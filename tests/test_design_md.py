"""design_md.py(DESIGN.md との相互変換)と gate.py(完了ゲート)のテスト。

  python -m unittest discover -s tests -v
"""
from __future__ import annotations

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
FIX = Path(__file__).resolve().parent / "fixtures"
PROFILE = ROOT / "design-taste" / "examples" / "profile-example.md"
FOREIGN = FIX / "design" / "DESIGN.md"

sys.path.insert(0, str(SCRIPTS))
import design_md  # noqa: E402
import taste_lib  # noqa: E402
from render_check import find_browser  # noqa: E402


def run(script: str, *args: str, stdin: str | None = None, cwd: Path | None = None):
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True, text=True, encoding="utf-8", input=stdin, cwd=cwd,
    )
    return proc


class YamlTreeTest(unittest.TestCase):
    """PyYAML がない環境でも、DESIGN.md の2段の入れ子とプロファイルを読めること。"""

    def parse(self, text):
        with mock.patch.dict(sys.modules, {"yaml": None}):
            return taste_lib.parse_yaml_tree(text)

    def test_nested_maps(self):
        text = FOREIGN.read_text(encoding="utf-8").split("---")[1]
        data = self.parse(text)
        self.assertEqual(data["typography"]["headline-lg"]["fontFamily"], "Public Sans")
        self.assertEqual(data["typography"]["headline-lg"]["fontWeight"], 600)
        self.assertEqual(data["components"]["button-primary"]["backgroundColor"], "{colors.tertiary}")
        self.assertEqual(data["colors"]["primary"], "#1A1C1E")

    def test_profile_same_as_pyyaml_shape(self):
        head = PROFILE.read_text(encoding="utf-8").split("---")[1]
        data = self.parse(head)
        self.assertEqual(data["radius"], [0, 2])
        self.assertEqual(data["colors"]["accent"], "#2E4A7D")
        self.assertEqual(data["axes_range"]["density"], "1-3")
        self.assertIn("→", data["banned_patterns"])

    def test_list_of_maps_and_unquoted_reference(self):
        data = self.parse("omitted:\n  - spacing\n  - section: rounded\n    reason: none\nref: {colors.primary}\n")
        self.assertEqual(data["omitted"], ["spacing", {"section": "rounded", "reason": "none"}])
        self.assertEqual(data["ref"], "{colors.primary}")


class RoundTripTest(unittest.TestCase):
    def test_profile_survives_export_and_import(self):
        design = design_md.profile_to_design(PROFILE.read_text(encoding="utf-8"))
        tokens, body = design_md.read_design_md(design)
        self.assertEqual(tokens["version"], "alpha")
        self.assertEqual(tokens["colors"]["primary"], "#2E4A7D")
        self.assertIn("headline-display", tokens["typography"])
        data, parts, notes = design_md.design_to_profile(tokens, body)
        original = taste_lib.load_profile(PROFILE)
        for key in ("axes", "colors", "fonts", "radius", "spacing", "banned_patterns"):
            self.assertEqual(data[key], original[key], key)
        self.assertEqual(notes, [])
        self.assertIn("書影を主役", parts["do"])
        self.assertIn("影・グラデーション", parts["dont"])
        self.assertNotIn("機械チェック対象", parts["dont"])
        self.assertIn("縦書き", parts["signature"])
        self.assertIn("新刊一覧が寂しい", parts["log"])

    def test_imported_markdown_is_a_loadable_profile(self):
        design = design_md.profile_to_design(PROFILE.read_text(encoding="utf-8"))
        data, parts, _ = design_md.design_to_profile(*design_md.read_design_md(design))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "profile.md"
            p.write_text(design_md.profile_markdown(data, parts, "DESIGN.md"), encoding="utf-8")
            again = taste_lib.load_profile(p)
            self.assertEqual(again["colors"], taste_lib.load_profile(PROFILE)["colors"])
            self.assertIn("藍。本の帯の色から", p.read_text(encoding="utf-8"))  # 色の意味のコメントも戻る

    def test_screens_survive_round_trip(self):
        text = PROFILE.read_text(encoding="utf-8").replace(
            "shadows: none", 'shadows: none\nscreens:\n  contact:\n    match: ["contact.html"]\n    axes:\n      ornament: 1\n    allow_patterns: ["linear-gradient"]', 1)
        data, parts, _ = design_md.design_to_profile(*design_md.read_design_md(design_md.profile_to_design(text)))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "profile.md"
            p.write_text(design_md.profile_markdown(data, parts, "DESIGN.md"), encoding="utf-8")
            screens = taste_lib.load_profile(p)["screens"]
        self.assertEqual(screens, {"contact": {"match": ["contact.html"], "axes": {"ornament": 1},
                                               "allow_patterns": ["linear-gradient"]}})


class ForeignDesignMdTest(unittest.TestCase):
    """他のツールが書いた DESIGN.md を取り込めること。"""

    def setUp(self):
        self.data, self.parts, self.notes = design_md.design_to_profile(
            *design_md.read_design_md(FOREIGN.read_text(encoding="utf-8"))
        )

    def test_tokens(self):
        d = self.data
        self.assertEqual(d["colors"]["accent"], "#1A1C1E")
        self.assertEqual(d["colors"]["bg"], "#F7F5F2")
        self.assertEqual(d["colors"]["tertiary"], "#B8422E")
        self.assertEqual(d["fonts"]["display"], "Public Sans")
        self.assertEqual(d["fonts"]["body"], "Source Serif 4")
        self.assertEqual(d["allowed_fonts"], ["IBM Plex Mono"])
        self.assertEqual(d["radius"], [4, 999])
        self.assertEqual(d["spacing"], [8, 16])

    def test_prose_and_notes(self):
        self.assertIn("Quiet, editorial", self.parts["character"])
        self.assertIn("generous margins", self.parts["do"])
        self.assertIn("more than one accent", self.parts["dont"])
        self.assertIn("Tertiary is reserved", self.parts["notes"])
        self.assertTrue(any("テイスト軸" in n for n in self.notes))

    def test_check_profile_accepts_design_md(self):
        proc = run("check_profile.py", "--profile", str(FOREIGN), str(FIX / "off_palette.html"))
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("#FF00AA", proc.stdout)

    def test_exported_design_md_checks_like_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "DESIGN.md"
            proc = run("design_md.py", "export", "--profile", str(PROFILE), "--out", str(out))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            ok = run("check_profile.py", "--profile", str(out), str(FIX / "var_ok.html"))
            self.assertEqual(ok.returncode, 0, ok.stdout)
            bad = run("check_profile.py", "--profile", str(out), str(FIX / "var_font.html"))
            self.assertEqual(bad.returncode, 1, bad.stdout)

    def test_cli_does_not_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "profile.md"
            out.write_text("育てたプロファイル", encoding="utf-8")
            proc = run("design_md.py", "import", str(FOREIGN), "--out", str(out))
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(out.read_text(encoding="utf-8"), "育てたプロファイル")


class Utf8OutputTest(unittest.TestCase):
    """Windows(cp932)でも出力が UTF-8 になること。PYTHONIOENCODING で cp932 を強制して確かめる。"""

    def test_scripts_print_utf8_under_cp932(self):
        env = dict(os.environ, PYTHONIOENCODING="cp932", PYTHONUTF8="0")
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "check_profile.py"), "--profile", str(PROFILE), str(FIX / "off_palette.html")],
            capture_output=True, env=env,
        )
        out = proc.stdout.decode("utf-8")  # cp932 のままなら UnicodeDecodeError になる
        self.assertIn("パレット外", out)


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def hook(self, sub: str, payload: dict, env: dict | None = None):
        payload = {"cwd": str(self.dir), **payload}
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "gate.py"), sub], input=json.dumps(payload), capture_output=True,
            text=True, encoding="utf-8", env=dict(os.environ, **(env or {})),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout) if proc.stdout.strip() else None

    def write(self, name: str, source: Path) -> Path:
        p = self.dir / name
        p.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        self.hook("record", {"tool_name": "Write", "tool_input": {"file_path": str(p)}})
        return p

    def test_nothing_recorded_allows_stop(self):
        self.assertIsNone(self.hook("check", {}))

    def test_ignores_non_ui_files(self):
        self.hook("record", {"tool_input": {"file_path": str(self.dir / "notes.md")}})
        self.assertFalse((self.dir / ".design-taste" / "gate-state.json").exists())

    def test_profile_violation_blocks_then_gives_up(self):
        (self.dir / "DESIGN.md").write_text(FOREIGN.read_text(encoding="utf-8"), encoding="utf-8")
        self.write("page.html", FIX / "off_palette.html")
        env = {"DESIGN_TASTE_GATE_MAX_ROUNDS": "2"}
        first = self.hook("check", {}, env)
        self.assertEqual(first["decision"], "block")
        self.assertIn("#FF00AA", first["reason"])
        self.assertIn("1/2", first["reason"])
        self.assertEqual(self.hook("check", {}, env)["decision"], "block")
        last = self.hook("check", {}, env)  # 上限を超えたら止めずにユーザーへ表示
        self.assertNotIn("decision", last)
        self.assertIn("エラーが残っています", last["systemMessage"])
        self.assertIsNone(self.hook("check", {}, env))  # 記録は消える

    def test_install_keeps_existing_settings(self):
        settings = self.dir / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"permissions": {"allow": ["Bash(ls)"]}}), encoding="utf-8")
        for _ in range(2):  # 2回入れても重複しない
            proc = run("gate.py", "install", "--project", str(self.dir))
            self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(settings.read_text(encoding="utf-8"))
        self.assertEqual(data["permissions"], {"allow": ["Bash(ls)"]})
        self.assertEqual(len(data["hooks"]["Stop"]), 1)
        self.assertEqual(len(data["hooks"]["PostToolUse"]), 1)
        self.assertIn("gate.py", data["hooks"]["Stop"][0]["hooks"][0]["command"])

    @unittest.skipUnless(find_browser(None), "Chrome / Edge / Chromium が見つからない")
    def test_overflow_blocks_and_fix_passes(self):
        page = self.write("page.html", FIX / "render_overflow.html")
        res = self.hook("check", {})
        self.assertEqual(res["decision"], "block")
        self.assertIn("はみ出し", res["reason"])
        page.write_text((FIX / "render_clean.html").read_text(encoding="utf-8"), encoding="utf-8")
        res = self.hook("check", {})
        self.assertNotIn("decision", res)
        self.assertIn("通過", res["systemMessage"])


if __name__ == "__main__":
    unittest.main()
