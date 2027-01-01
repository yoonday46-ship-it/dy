#!/usr/bin/env node
// 사용법: capture.js list <주소>  |  capture.js shot <주소> <저장.png> [CSS 선택자]
const fs = require('fs'), path = require('path');
const [mode, url, out, sel] = process.argv.slice(2);
if (!['list', 'shot'].includes(mode) || !/^https?:\/\//.test(url || '') || (mode === 'shot' && !out)) {
  console.error('사용법: capture.js list <주소> | capture.js shot <주소> <저장.png> [CSS 선택자]');
  process.exit(2);
}
let chromium;
try { ({ chromium } = require('playwright')); }
catch { console.error('Playwright가 없습니다. npm i playwright && npx playwright install chromium'); process.exit(2); }

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 2 });
    const res = await page.goto(url, { waitUntil: 'load', timeout: 45000 });
    if (res && res.status() >= 400) throw new Error(`페이지 오류 ${res.status()}`);
    await page.waitForTimeout(1500);
    if (mode === 'list') {
      const items = await page.evaluate(() => [...document.querySelectorAll('img,svg,canvas,table,video,iframe')]
        .filter(el => el.checkVisibility({ opacityProperty: true, visibilityProperty: true }))
        .map(el => {
          const r = el.getBoundingClientRect(), parts = [];
          for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
            if (e.id) { parts.unshift('#' + CSS.escape(e.id)); break; }
            const same = e.parentElement ? [...e.parentElement.children].filter(c => c.tagName === e.tagName) : [e];
            parts.unshift(e.tagName.toLowerCase() + (same.length > 1 ? `:nth-of-type(${same.indexOf(e) + 1})` : ''));
          }
          const label = el.getAttribute('alt') || el.getAttribute('aria-label') || el.getAttribute('title')
            || el.caption?.innerText || el.closest('figure')?.querySelector('figcaption')?.innerText || '';
          return { kind: el.tagName.toLowerCase(), size: `${Math.round(r.width)}x${Math.round(r.height)}`, w: r.width, h: r.height,
            label: label.trim().slice(0, 120), src: el.currentSrc || el.getAttribute('src') || undefined, selector: parts.join(' > ') };
        }).filter(i => i.w >= 200 && i.h >= 100).map(({ w, h, ...i }) => i));
      console.log(JSON.stringify(items, null, 1));
    } else {
      if (sel) await page.locator(sel).first().screenshot({ path: out });
      else await page.screenshot({ path: out });
      const log = path.join(path.dirname(out), 'captures.json');
      const all = fs.existsSync(log) ? JSON.parse(fs.readFileSync(log, 'utf8')) : [];
      all.push({ file: path.basename(out), url: page.url(), title: await page.title(), captured_at: new Date().toISOString() });
      fs.writeFileSync(log, JSON.stringify(all, null, 1));
      console.log('저장:', out);
    }
  } finally { await browser.close(); }
})().catch(e => { console.error('실패:', e.message); process.exit(1); });
