"""画面ごとの使い分け(プロファイルの screens)のテスト。"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "design-taste" / "scripts"
PROFILE = ROOT / "design-taste" / "examples" / "profile-example.md"
sys.path.insert(0, str(SCRIPTS))
import taste_lib  # noqa: E402

SCREENS = '''
screens:
  works:
    match: ["works/*.html"]
    axes:
      ornament: 3
    allow_patterns: ["linear-gradient"]
    note: "作品紹介では手描きの線を活かす"
  contact:
    match: ["contact.html"]
    axes:
      ornament: 1
    colors:
      error: "#B3261E"
'''

PAGE = '<!doctype html><html><head><style>{css}</style></head><body><p>本文</p></body></html>'


class ScreensTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".git").mkdir()
        (self.root / ".design-taste").mkdir()
        (self.root / "works").mkdir()
        text = PROFILE.read_text(encoding="utf-8")
        head, rest = text.split("\n---", 1)
        self.profile_path = self.root / ".design-taste" / "profile.md"
        self.profile_path.write_text(head + SCREENS.rstrip() + "\n---" + rest, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, rel, css):
        p = self.root / rel
        p.write_text(PAGE.format(css=css), encoding="utf-8")
        return p

    def check(self, *pages):
        proc = subprocess.run([sys.executable, str(SCRIPTS / "check_profile.py"), *map(str, pages)],
                              capture_output=True, text=True, encoding="utf-8")
        return [l for l in proc.stdout.splitlines() if l.startswith("ERROR")]

    def test_screen_lookup_and_merge(self):
        prof = taste_lib.load_profile(self.profile_path)
        name, _ = taste_lib.screen_for(prof, self.profile_path, self.root / "works" / "gear.html")
        self.assertEqual(name, "works")
        eff = taste_lib.profile_for_page(prof, self.profile_path, self.root / "contact.html")
        self.assertEqual(eff["axes"]["ornament"], 1)
        self.assertIn("error", eff["colors"])
        self.assertNotIn("error", prof["colors"])  # 元は変えない
        self.assertIs(taste_lib.profile_for_page(prof, self.profile_path, self.root / "index.html"), prof)

    def test_screen_color_allowed_only_on_that_screen(self):
        css = ".err { color: #B3261E; }"
        self.assertEqual(self.check(self.page("contact.html", css)), [])
        self.assertTrue(self.check(self.page("index.html", css)))

    def test_allow_patterns_lifts_ban_only_on_that_screen(self):
        css = ".hand { background: linear-gradient(#FBFAF6, #F1EEE4); }"
        self.assertEqual(self.check(self.page("works/gear.html", css)), [])
        errs = self.check(self.page("index.html", css))
        self.assertTrue(any("linear-gradient" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
