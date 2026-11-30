"""check_profile.py と render_check.py の回帰テスト。

  python -m unittest discover -s tests -v
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "design-taste" / "scripts"
FIX = Path(__file__).resolve().parent / "fixtures"
PROFILE = ROOT / "design-taste" / "examples" / "profile-example.md"

sys.path.insert(0, str(SCRIPTS))
from taste_lib import resolve_vars  # noqa: E402
from render_check import find_browser  # noqa: E402


def run(script: str, *args: str):
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args], capture_output=True, text=True, encoding="utf-8"
    )
    lines = proc.stdout.splitlines()
    errors = [l for l in lines if l.startswith("ERROR")]
    warns = [l for l in lines if l.startswith("WARN")]
    return proc.returncode, errors, warns


def check(*files: str, profile: Path = PROFILE):
    return run("check_profile.py", "--profile", str(profile), *(str(FIX / f) for f in files))


class ResolveVarsTest(unittest.TestCase):
    def test_nested_and_fallback(self):
        props = {"--a": ["var(--b)"], "--b": ["4px"]}
        self.assertEqual(resolve_vars("var(--a) var(--x, 2px)", props), ["4px 2px"])

    def test_multiple_definitions(self):
        self.assertEqual(sorted(resolve_vars("var(--r)", {"--r": ["2px", "10px"]})), ["10px", "2px"])

    def test_unresolved_is_marked(self):
        self.assertTrue(resolve_vars("var(--none)", {})[0].startswith("unresolved("))

    def test_self_reference_terminates(self):
        resolve_vars("var(--a)", {"--a": ["var(--a)"]})  # 無限ループしないこと


class CssVariableTest(unittest.TestCase):
    def test_font_via_variable_is_checked(self):
        code, errors, _ = check("var_font.html")
        self.assertEqual(code, 1)
        self.assertTrue(any("Inter" in e and "var 経由" in e for e in errors), errors)

    def test_radius_via_variable_is_checked(self):
        _, errors, _ = check("var_radius.html")
        self.assertTrue(any("12px" in e for e in errors), errors)

    def test_variables_matching_profile_pass(self):
        code, errors, warns = check("var_ok.html")
        self.assertEqual((code, errors, warns), (0, [], []))

    def test_every_definition_is_checked(self):
        _, errors, _ = check("var_dark_mode.html")
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("10px", errors[0])

    def test_variable_defined_in_another_file(self):
        _, errors, _ = check("var_split.css", "var_split.html")
        self.assertTrue(any("Inter" in e for e in errors), errors)

    def test_unresolved_variable_warns(self):
        code, errors, warns = check("var_unresolved.html")
        self.assertEqual((code, errors), (0, []))
        self.assertTrue(any("--font-nowhere" in w for w in warns), warns)


class EyebrowTest(unittest.TestCase):
    def test_multiline_rule(self):
        _, _, warns = check("eyebrow_multiline.html")
        self.assertTrue(any("eyebrow" in w for w in warns), warns)

    def test_single_line_rule(self):
        _, _, warns = check("eyebrow_oneline.html")
        self.assertTrue(any("eyebrow" in w for w in warns), warns)


class FallbackFontTest(unittest.TestCase):
    def test_system_gothic_fallback_allowed(self):
        self.assertEqual(check("jp_fallback_gothic.html")[:2], (0, []))

    def test_system_mincho_fallback_allowed(self):
        self.assertEqual(check("jp_fallback_mincho.html")[:2], (0, []))

    def test_system_font_in_first_position_is_error(self):
        _, errors, _ = check("system_font_first.html")
        self.assertTrue(any("Hiragino Sans" in e for e in errors), errors)

    def test_profile_fallback_fonts(self):
        _, errors, _ = check("fallback_custom.html")
        self.assertTrue(any("BIZ UDPGothic" in e for e in errors), errors)
        text = PROFILE.read_text(encoding="utf-8").replace(
            "radius: [0, 2]", 'radius: [0, 2]\nfallback_fonts: ["BIZ UDPGothic"]', 1
        )
        with tempfile.TemporaryDirectory() as tmp:
            prof = Path(tmp) / "profile.md"
            prof.write_text(text, encoding="utf-8")
            self.assertEqual(check("fallback_custom.html", profile=prof)[:2], (0, []))


class RegressionTest(unittest.TestCase):
    def test_off_palette_color(self):
        _, errors, _ = check("off_palette.html")
        self.assertTrue(any("#FF00AA" in e for e in errors), errors)


@unittest.skipUnless(find_browser(None), "Chrome / Edge / Chromium が見つからない")
class RenderCheckTest(unittest.TestCase):
    def test_clean_page(self):
        code, errors, _ = run("render_check.py", str(FIX / "render_clean.html"))
        self.assertEqual((code, errors), (0, []))

    def test_overflow_at_360(self):
        code, errors, _ = run("render_check.py", str(FIX / "render_overflow.html"))
        self.assertEqual(code, 1)
        self.assertTrue(any("はみ出し" in e and "div.wide" in e for e in errors), errors)

    def test_low_contrast(self):
        _, errors, _ = run("render_check.py", str(FIX / "render_low_contrast.html"))
        self.assertTrue(any("薄すぎる本文" in e for e in errors), errors)
        # 32px の #888(3.5:1)は大きい文字の基準 3:1 を満たす
        self.assertFalse(any("大きい見出し" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
