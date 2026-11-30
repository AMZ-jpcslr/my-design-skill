#!/usr/bin/env python3
"""生成した HTML をブラウザで実際に描画して、品質の床を確かめる。

check_profile.py はソースを読むだけなので、描画しないと分からないものをここで見る。

  1. 幅 360px で横にはみ出していないか(はみ出している要素も挙げる)
  2. 文字と背景のコントラスト比(WCAG AA: 本文 4.5:1、大きい文字 3:1)

使い方:
  python render_check.py out.html [other.html ...]
  python render_check.py out.html --width 360,768   # 複数の幅ではみ出しを見る
  python render_check.py out.html --width 375 --browser "C:/Program Files/Google/Chrome/Application/chrome.exe"

必要なもの: Chrome / Edge / Chromium のどれか(外部の Python ライブラリは不要)。
見つからないときは --browser か環境変数 CHROME_PATH で場所を指定する。
ブラウザの初回起動が遅いなどで結果が取れないときは、待ち時間を延ばして自動で再試行する(--retries、既定 3 回)。

結果:
  ERROR  はみ出し / コントラスト不足(終了コード 1)
  WARN   背景が画像やグラデーションで、コントラストを計算できなかった文字など
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from taste_lib import force_utf8  # noqa: E402

MARKER_ID = "__design_taste_render_check__"

# ページに差し込む計測スクリプト。結果は JSON にして <pre id=MARKER_ID> に書き、--dump-dom で読み出す。
PROBE_JS = r"""
(() => {
  const MARKER = "%MARKER%";
  const parse = c => { const m = c.match(/[\d.]+/g); return m ? m.map(Number) : [0, 0, 0, 0]; };
  const alpha = c => { const p = parse(c); return p.length > 3 ? p[3] : 1; };
  const lum = ([r, g, b]) => {
    const f = x => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const blend = (top, bottom) => {
    const a = top.length > 3 ? top[3] : 1;
    return [0, 1, 2].map(i => top[i] * a + bottom[i] * (1 - a));
  };
  const describe = el => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += "#" + el.id;
    else if (el.classList.length) s += "." + [...el.classList].slice(0, 2).join(".");
    return s;
  };
  // 文字の背後にある背景色を、祖先をたどって合成する。画像やグラデーションに当たったら null。
  const backgroundOf = el => {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage && s.backgroundImage !== "none") return null;
      const c = s.backgroundColor;
      if (alpha(c) > 0) { layers.push(parse(c)); if (alpha(c) >= 1) break; }
    }
    let base = [255, 255, 255];
    for (let i = layers.length - 1; i >= 0; i--) base = blend(layers[i], base);
    return base;
  };
  const run = () => {
    const vw = document.documentElement.clientWidth;
    const out = { width: vw, overflow: [], scrollWidth: document.documentElement.scrollWidth,
                  contrast: [], unknown: [], checked: 0 };
    // 1. はみ出し: 右端がビューポートを超える要素のうち、親ははみ出していない最上位のもの
    if (out.scrollWidth > vw + 1) {
      const over = [...document.body.querySelectorAll("*")].filter(e => {
        const r = e.getBoundingClientRect();
        return r.width > 0 && r.right > vw + 1 && getComputedStyle(e).position !== "fixed";
      });
      const top = over.filter(e => !over.includes(e.parentElement));
      out.overflow = top.slice(0, 8).map(e => ({ el: describe(e), right: Math.round(e.getBoundingClientRect().right) }));
    }
    // 2. コントラスト: 自分の直下に文字を持つ、見えている要素
    const seen = new Set();
    for (const e of document.body.querySelectorAll("*")) {
      if (["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE"].includes(e.tagName) || e.id === MARKER) continue;
      const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join("").trim();
      if (!own) continue;
      const s = getComputedStyle(e);
      const r = e.getBoundingClientRect();
      if (r.width === 0 || r.height === 0 || s.visibility === "hidden" || parseFloat(s.opacity) === 0) continue;
      if (alpha(s.color) === 0) continue;  // 透明文字(グラデーション文字など)
      out.checked++;
      const bg = backgroundOf(e);
      const text = own.replace(/\s+/g, " ").slice(0, 24);
      if (!bg) { out.unknown.push({ el: describe(e), text }); continue; }
      const fg = blend(parse(s.color), bg);
      const cr = ratio(fg, bg);
      const size = parseFloat(s.fontSize), weight = parseInt(s.fontWeight, 10) || 400;
      const large = size >= 24 || (size >= 18.66 && weight >= 700);
      const need = large ? 3 : 4.5;
      if (cr < need) {
        const key = describe(e) + "|" + s.color + "|" + cr.toFixed(2);
        if (seen.has(key)) continue;
        seen.add(key);
        out.contrast.push({ el: describe(e), text, ratio: +cr.toFixed(2), need, size });
      }
    }
    // 外側のページ(幅を固定した iframe の親)に結果を渡す。単体で開かれたときは自分に書く
    if (window.parent !== window) { window.parent.postMessage({ [MARKER]: out }, "*"); return; }
    const pre = document.createElement("pre");
    pre.id = MARKER;
    pre.textContent = JSON.stringify(out);
    document.body.appendChild(pre);
  };
  // Web フォントの読み込みを待つ。ただし読み込みが終わらないページでも 3 秒で計測に進む
  const fontsReady = document.fonts ? document.fonts.ready : Promise.resolve();
  const go = () => Promise.race([fontsReady, new Promise(r => setTimeout(r, 3000))]).then(() => setTimeout(run, 300));
  if (document.readyState === "complete") go(); else window.addEventListener("load", go);
})();
"""

BROWSER_CANDIDATES = [
    # Windows
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    # macOS
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]
BROWSER_NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge", "chrome"]


def find_browser(explicit: str | None) -> str | None:
    for cand in (explicit, os.environ.get("CHROME_PATH")):
        if cand and Path(cand).exists():
            return cand
    for name in BROWSER_NAMES:
        found = shutil.which(name)
        if found:
            return found
    local = os.environ.get("LOCALAPPDATA")
    extra = [str(Path(local) / "Google/Chrome/Application/chrome.exe")] if local else []
    for cand in BROWSER_CANDIDATES + extra:
        if Path(cand).exists():
            return cand
    # Playwright が入れた Chromium(PLAYWRIGHT_BROWSERS_PATH / 既定の置き場所)
    roots = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH"), "/opt/pw-browsers", str(Path.home() / ".cache/ms-playwright")]
    for root in filter(None, roots):
        for exe in sorted(Path(root).glob("chromium-*/chrome-linux*/chrome")):
            return str(exe)
    return None


def instrument(src: Path) -> str:
    """計測スクリプトを差し込んだ HTML を返す。相対パスの画像や CSS が読めるよう <base> も足す。"""
    text = src.read_text(encoding="utf-8", errors="replace")
    base = f'<base href="{html.escape(src.resolve().parent.as_uri())}/">'
    script = "<script>" + PROBE_JS.replace("%MARKER%", MARKER_ID) + "</script>"
    if re.search(r"<head[^>]*>", text, re.I):
        text = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + base, text, count=1, flags=re.I)
    else:
        text = base + text
    if re.search(r"</body>", text, re.I):
        return re.sub(r"(</body>)", lambda m: script + m.group(1), text, count=1, flags=re.I)
    return text + script


# ヘッドレスのブラウザはウィンドウを 500px より狭くできないことがあるので、
# 指定幅の iframe にページを入れて測る(メディアクエリも iframe の幅で効く)。
WRAPPER = """<!doctype html><html><head><meta charset="utf-8">
<style>html,body{{margin:0}}iframe{{border:0;display:block}}</style></head><body>
<iframe src="page.html" width="{w}" height="{h}"></iframe>
<script>
addEventListener("message", e => {{
  if (!e.data || !e.data["{marker}"]) return;
  const pre = document.createElement("pre");
  pre.id = "{marker}";
  pre.textContent = JSON.stringify(e.data["{marker}"]);
  document.body.appendChild(pre);
}});
</script></body></html>"""


def _render_once(browser: str, workdir: Path, wrapper: Path, width: int, height: int, timeout: int, budget_ms: int, attempt: int) -> dict:
    """ブラウザを1回起動して計測結果を返す。読み取れなければ RuntimeError。"""
    cmd = [
        browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
        "--no-default-browser-check", "--disable-background-networking", "--disable-component-update",
        "--disable-extensions", "--disable-sync",
        # 試行ごとに新しいプロファイルを使う(前回のプロセスがロックを握っていても影響しない)
        f"--user-data-dir={workdir / f'profile-{attempt}'}",
        f"--window-size={max(width, 800) + 40},{height + 200}", f"--virtual-time-budget={budget_ms}",
        "--allow-file-access-from-files", "--dump-dom", wrapper.as_uri(),
    ]
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        cmd.insert(1, "--no-sandbox")  # コンテナで root 実行するときに必要
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{timeout} 秒以内に描画が終わりませんでした")
    dom = proc.stdout.decode("utf-8", errors="replace")
    m = re.search(rf'<pre id="{MARKER_ID}">(.*?)</pre>', dom, re.S)
    if not m:
        err = proc.stderr.decode("utf-8", errors="replace").strip().splitlines()[-3:]
        raise RuntimeError("計測結果を読み取れませんでした" + (f"({' / '.join(err)})" if err else ""))
    return json.loads(html.unescape(m.group(1)))


def measure(browser: str, src: Path, width: int, height: int, timeout: int, retries: int = 3) -> dict:
    """描画して計測する。ブラウザの初回起動が遅いなどで結果が取れなかったときは、
    待ち時間(virtual-time-budget)を延ばして最大 retries 回まで試す。"""
    # Windows ではブラウザの子プロセスが少し遅れて終わり、一時フォルダの削除に失敗することがある。
    # 削除の失敗で計測を落とさないよう、自前で作って ignore_errors で消す。
    workdir = Path(tempfile.mkdtemp(prefix="render_check_"))
    try:
        page = workdir / "page.html"
        page.write_text(instrument(src), encoding="utf-8")
        wrapper = workdir / "wrapper.html"
        wrapper.write_text(WRAPPER.format(w=width, h=height, marker=MARKER_ID), encoding="utf-8")
        last_error: RuntimeError | None = None
        for attempt in range(1, max(1, retries) + 1):
            try:
                return _render_once(browser, workdir, wrapper, width, height, timeout, 10000 * attempt, attempt)
            except RuntimeError as e:
                last_error = e
                if attempt < retries:
                    time.sleep(attempt)  # 1秒、2秒…と間を空けて再試行
        raise RuntimeError(f"{last_error}。{retries} 回試しました")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def parse_widths(text: str) -> list[int]:
    widths = []
    for part in str(text).split(","):
        part = part.strip()
        if part:
            widths.append(int(part))
    if not widths:
        raise ValueError("幅の指定が空です")
    return widths


def run_checks(files, browser: str, widths=(360,), desktop_width: int = 1280, timeout: int = 60, retries: int = 3):
    """files を描画して (errors, warns) を返す。widths の各幅ではみ出し、desktop_width と最初の幅でコントラストを見る。"""
    errors, warns = [], []
    for f in files:
        src = Path(f)
        name = src.name
        try:
            results = [(w, measure(browser, src, w, 800, timeout, retries)) for w in widths]
            desktop = measure(browser, src, desktop_width, 900, timeout, retries)
        except RuntimeError as e:
            errors.append(f"{name}  描画できませんでした: {e}")
            continue

        for want, res in results:
            if res["width"] != want:
                warns.append(f"{name}  ブラウザの幅が {res['width']}px になりました(指定 {want}px)。結果は参考値")
            if res["scrollWidth"] > res["width"] + 1:
                where = "、".join(f"{o['el']}(右端 {o['right']}px)" for o in res["overflow"]) or "要素を特定できず"
                errors.append(f"{name}  幅 {res['width']}px で横にはみ出し(ページ幅 {res['scrollWidth']}px): {where}")

        # コントラストは PC 幅と最初の(いちばん狭い想定の)幅で見て、重複をまとめる
        seen = set()
        for label, res in (("PC", desktop), ("スマホ", results[0][1])):
            for c in res["contrast"]:
                key = (c["el"], c["text"], c["ratio"])
                if key in seen:
                    continue
                seen.add(key)
                errors.append(
                    f"{name}  コントラスト {c['ratio']}:1(必要 {c['need']}:1、{c['size']:g}px) {c['el']}「{c['text']}」[{label}]"
                )
        for u in desktop["unknown"][:5]:
            warns.append(f"{name}  背景が画像/グラデーションのため未判定: {u['el']}「{u['text']}」。目で確認する")
        if len(desktop["unknown"]) > 5:
            warns.append(f"{name}  ほか {len(desktop['unknown']) - 5} 件未判定")
    return errors, warns


def main():
    force_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--width", default="360", help="はみ出しを調べる幅。カンマ区切りで複数可(例: 360,768)。既定 360")
    ap.add_argument("--desktop-width", type=int, default=1280, help="コントラストを調べる幅。既定 1280")
    ap.add_argument("--browser", help="Chrome / Edge / Chromium の実行ファイル")
    ap.add_argument("--timeout", type=int, default=60, help="1回の描画の制限時間(秒)")
    ap.add_argument("--retries", type=int, default=3, help="結果が取れないときに試す回数。既定 3")
    args = ap.parse_args()

    browser = find_browser(args.browser)
    if not browser:
        print("Chrome / Edge / Chromium が見つかりません。--browser か環境変数 CHROME_PATH で指定してください。", file=sys.stderr)
        sys.exit(2)

    errors, warns = run_checks(
        args.files, browser, parse_widths(args.width), args.desktop_width, args.timeout, args.retries
    )
    for e in errors:
        print(f"ERROR  {e}")
    for w in warns:
        print(f"WARN   {w}")
    print(f"\n{len(errors)} 件のエラー、{len(warns)} 件の警告(ブラウザ: {Path(browser).name})")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
