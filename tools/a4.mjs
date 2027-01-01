// SeeCode 도표(HTML)를 A4 한 장 PDF로 만든다. 사용법: node tools/a4.mjs diagrams/이름.html
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const html = resolve(process.argv[2] ?? '');
if (!html.endsWith('.html')) { console.error('사용법: node tools/a4.mjs <도표.html>'); process.exit(1); }
const cli = fileURLToPath(new URL('../.claude/skills/seecode/scripts/seecode.mjs', import.meta.url));
console.log(execFileSync('node', [cli, 'export', html, '--formats', 'svg'], { encoding: 'utf8' }).trim());
const svg = readFileSync(html.replace(/\.html$/, '.svg'), 'utf8').replace(/<\?xml[^>]*>/, '');

const require = createRequire(import.meta.url);
let pw;
try { pw = require('playwright'); } catch { pw = require(execFileSync('npm', ['root', '-g'], { encoding: 'utf8' }).trim() + '/playwright'); }
const browser = await pw.chromium.launch();
const page = await browser.newPage();
const spec = JSON.parse(readFileSync(html.replace(/\.html$/, '.json'), 'utf8'));
const esc = (t = '') => String(t).replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]);
await page.setContent(`<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@500;800&display=swap">
<header><h1>${esc(spec.title)}</h1><p>${esc(spec.subtitle)}</p></header><main>${svg}</main>`, { waitUntil: 'networkidle' });
const { width, height } = await page.evaluate(() => {
  const s = document.querySelector('main svg');
  // 바깥 여백을 잘라 내용만 남긴다
  const bg = s.viewBox.baseVal;
  const boxes = [...s.querySelectorAll('path,rect,polygon,text,line,circle,ellipse')]
    .filter((e) => !e.closest('defs,marker,symbol')).map((e) => e.getBoundingClientRect())
    .filter((r) => r.width + r.height > 0);
  const m = s.getScreenCTM(), box = s.getBoundingClientRect();
  const inner = boxes.filter((r) => r.width < box.width * 0.98 || r.height < box.height * 0.98);
  const x0 = Math.max(bg.x, (Math.min(...inner.map((r) => r.left)) - m.e) / m.a - 6);
  const y0 = Math.max(bg.y, (Math.min(...inner.map((r) => r.top)) - m.f) / m.d - 6);
  const x1 = Math.min(bg.x + bg.width, (Math.max(...inner.map((r) => r.right)) - m.e) / m.a + 6);
  const y1 = Math.min(bg.y + bg.height, (Math.max(...inner.map((r) => r.bottom)) - m.f) / m.d + 6);
  s.setAttribute('viewBox', `${x0} ${y0} ${x1 - x0} ${y1 - y0}`);
  return { width: x1 - x0, height: y1 - y0 };
});
const landscape = width >= height;
const [pw_, ph] = landscape ? [297, 210] : [210, 297];
const [w, h] = [pw_ - 20, ph - 20 - 28]; // 여백 10mm, 제목 28mm
await page.addStyleTag({ content: `@page{size:A4 ${landscape ? 'landscape' : 'portrait'};margin:0}
*{margin:0;box-sizing:border-box}
body{width:${pw_}mm;height:${ph - 0.3}mm;padding:10mm;background:#fffdf8;color:#111827;font-family:"Noto Sans KR",sans-serif;overflow:hidden;-webkit-print-color-adjust:exact}
header{height:28mm;border-bottom:.8mm solid #c2410c;margin-bottom:0}
h1{font-size:${landscape ? 32 : 28}pt;font-weight:800;line-height:1.2;word-break:keep-all}p{font-size:${landscape ? 14 : 12}pt;font-weight:500;line-height:1.5;word-break:keep-all}
main{height:${h}mm;padding-top:4mm}main svg{display:block;width:100%!important;height:100%!important;max-width:none!important}` });
await page.evaluate(() => document.fonts.ready);
const out = html.replace(/\.html$/, '_A4.pdf');
await page.pdf({ path: out, preferCSSPageSize: true, printBackground: true });
await browser.close();
const fill = Math.min(w / width, h / height);
console.log(JSON.stringify({ pdf: out, 채움률: Math.round(100 * (width * fill * height * fill) / (w * h)) + '%' }));
