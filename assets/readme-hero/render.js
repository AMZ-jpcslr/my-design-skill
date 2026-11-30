const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  for (const scheme of ['light', 'dark']) {
    const p = await b.newPage({ viewport: { width: 1280, height: 640 }, deviceScaleFactor: 2, colorScheme: scheme });
    await p.goto('file://' + process.cwd() + '/assets/readme-hero/hero.html');
    await p.evaluate(() => document.fonts.ready);
    await p.waitForTimeout(800);
    console.log(scheme, await p.evaluate(() => [document.fonts.check('600 60px "IBM Plex Sans JP"', '好'), document.documentElement.scrollHeight]));
    await p.screenshot({ path: `assets/readme-hero/hero-${scheme}.png` });
  }
  await b.close();
})();
