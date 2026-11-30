// node render.js <dir>  : screenshot wiring_rev4.html / schematic_rev4.html -> PNG
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const dir = process.argv[2];
  const b = await chromium.launch();
  for (const [f, out] of [['wiring_rev4.html', 'Furuta_최종_배선도_rev4c.png'], ['schematic_rev4.html', 'Furuta_최종_회로도_rev4c.png']]) {
    const p = await b.newPage({ deviceScaleFactor: 2, viewport: { width: 1800, height: 1200 } });
    await p.goto('file://' + path.join(dir, f));
    await p.waitForTimeout(1500);
    await (await p.$('.sheet')).screenshot({ path: path.join(dir, out) });
  }
  await b.close();
})();
