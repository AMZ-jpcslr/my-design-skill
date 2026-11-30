"""プロファイルがプロジェクトごとに独立していることのテスト。

  python -m unittest discover -s tests -v
"""
from __future__ import annotations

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
import taste_lib  # noqa: E402


def run(script: str, *args: str, cwd: Path | None = None, home: Path | None = None):
    env = dict(os.environ)
    if home:
        env.update(HOME=str(home), USERPROFILE=str(home))
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env,
    )


class ProjectIsolationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.home = base / "home"
        self.a = base / "work" / "shop"
        self.b = base / "work" / "blog"
        for d in (self.home / ".design-taste", self.a / ".git", self.b / ".git", self.a / "src" / "pages"):
            d.mkdir(parents=True)
        # 個人のプロファイル(以前の置き場所)。どのプロジェクトからも読まれてはいけない
        (self.home / ".design-taste" / "profile.md").write_text(PROFILE.read_text(encoding="utf-8"), encoding="utf-8")
        self.patch = mock.patch.object(Path, "home", return_value=self.home)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_each_project_uses_only_its_own_file(self):
        (self.a / ".design-taste").mkdir()
        (self.a / ".design-taste" / "profile.md").write_text(PROFILE.read_text(encoding="utf-8"), encoding="utf-8")
        (self.b / "DESIGN.md").write_text(FOREIGN.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertEqual(taste_lib.find_project_profile(self.a / "src" / "pages"), self.a / ".design-taste" / "profile.md")
        self.assertEqual(taste_lib.find_project_profile(self.b / "index.html"), self.b / "DESIGN.md")

    def test_profile_md_wins_over_design_md_without_mixing(self):
        (self.a / ".design-taste").mkdir()
        (self.a / ".design-taste" / "profile.md").write_text(PROFILE.read_text(encoding="utf-8"), encoding="utf-8")
        (self.a / "DESIGN.md").write_text(FOREIGN.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertEqual(taste_lib.find_project_profile(self.a), self.a / ".design-taste" / "profile.md")

    def test_nested_deliverables_are_separate(self):
        """同じリポジトリの中でも、README の画像用とサイト用は別のプロファイルになる。"""
        (self.a / ".design-taste").mkdir()
        (self.a / ".design-taste" / "profile.md").write_text(PROFILE.read_text(encoding="utf-8"), encoding="utf-8")
        hero = self.a / "assets" / "readme-hero"
        (hero / ".design-taste").mkdir(parents=True)
        (hero / ".design-taste" / "profile.md").write_text("---\nname: hero\n---\n", encoding="utf-8")
        self.assertEqual(taste_lib.find_project_profile(hero / "hero.html"), hero / ".design-taste" / "profile.md")
        self.assertEqual(taste_lib.find_project_profile(self.a / "src" / "pages"), self.a / ".design-taste" / "profile.md")

    def test_project_without_profile_does_not_fall_back_to_home(self):
        self.assertIsNone(taste_lib.find_project_profile(self.b))

    def test_folder_inside_home_without_project_finds_nothing(self):
        loose = self.home / "Desktop"
        loose.mkdir()
        self.assertIsNone(taste_lib.find_project_profile(loose))

    def test_check_profile_auto_detects_project(self):
        (self.b / "DESIGN.md").write_text(FOREIGN.read_text(encoding="utf-8"), encoding="utf-8")
        page = self.b / "page.html"
        page.write_text((FIX / "off_palette.html").read_text(encoding="utf-8"), encoding="utf-8")
        proc = run("check_profile.py", str(page), home=self.home)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("Daylight Prestige", proc.stdout)  # よみち書房(個人)ではなく、このプロジェクトの DESIGN.md

    def test_check_profile_without_project_profile_says_so(self):
        page = self.a / "page.html"
        page.write_text("<html></html>", encoding="utf-8")
        proc = run("check_profile.py", str(page), home=self.home)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("見つかりません", proc.stderr)


class NewProfileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.home, self.a, self.b = base / "home", base / "shop", base / "blog"
        for d in (self.home, self.a / ".git", self.b / ".git"):
            d.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def np(self, *args, cwd):
        return run("new_profile.py", *args, cwd=cwd, home=self.home)

    def test_blank_profile_in_project(self):
        proc = self.np(cwd=self.a)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((self.a / ".design-taste" / "profile.md").is_file())

    def test_profile_for_a_subfolder_deliverable(self):
        self.np(cwd=self.a)
        hero = self.a / "assets" / "readme-hero"
        hero.mkdir(parents=True)
        proc = self.np("--project", str(hero), cwd=self.a)
        self.assertEqual(proc.returncode, 0, proc.stderr)  # 親に profile があっても別に作れる
        self.assertTrue((hero / ".design-taste" / "profile.md").is_file())

    def test_copy_is_independent(self):
        self.np("--from", str(PROFILE), cwd=self.a)
        self.np("--from", str(self.a / ".design-taste" / "profile.md"), cwd=self.b)
        pa, pb = self.a / ".design-taste" / "profile.md", self.b / ".design-taste" / "profile.md"
        self.assertIn("ひな形としてコピー", pb.read_text(encoding="utf-8"))
        pb.write_text(pb.read_text(encoding="utf-8").replace("#2E4A7D", "#123456"), encoding="utf-8")
        self.assertIn("#2E4A7D", pa.read_text(encoding="utf-8"))  # コピー元は変わらない

    def test_template_round_trip_and_no_overwrite(self):
        self.np("--from", str(PROFILE), cwd=self.a)
        self.assertEqual(self.np("--save-template", "books", cwd=self.a).returncode, 0)
        self.assertIn("books", self.np("--list", cwd=self.b).stdout)
        self.assertEqual(self.np("--from-template", "books", cwd=self.b).returncode, 0)
        self.assertEqual(self.np(cwd=self.b).returncode, 2)  # 既にあるので上書きしない
        self.assertIn("よみち書房", (self.b / ".design-taste" / "profile.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
