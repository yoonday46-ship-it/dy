#!/usr/bin/env node
// 대본.json 하나로 첫 영상 프로젝트를 만든다. 사용: node new-video.mjs 대본.json 새폴더
import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { basename, dirname, extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
const die = (m) => { console.error(m); process.exit(1); };
const [src, out] = process.argv.slice(2);
if (!src || !out) die("사용: node new-video.mjs 대본.json 새폴더");
if (existsSync(out)) die(`이미 있는 폴더입니다: ${out}\n원본을 지키려고 덮어쓰지 않습니다. 새 이름을 쓰세요(예: ${out}_v2).`);
const spec = JSON.parse(readFileSync(src, "utf8"));
if (!Array.isArray(spec.장면) || !spec.장면.length) die("대본에 '장면'이 없습니다.");
spec.장면.forEach((s, i) => s.제목 || die(`${i + 1}번째 장면에 '제목'이 없습니다.`));
const wide = spec.방향 === "가로";
const [W, H] = wide ? [1920, 1080] : [1080, 1920];
const assets = join(dirname(fileURLToPath(import.meta.url)), "..", "assets");
const from = (f) => resolve(dirname(src), f);

const length = (f) => {
  const r = spawnSync("ffprobe", ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], { encoding: "utf8" });
  return Number(r.stdout) || die(`소리 길이를 읽지 못했습니다: ${f}`);
};
const media = [...spec.장면.map((s) => s.음성), spec.배경음악].filter(Boolean);
for (const f of media) existsSync(from(f)) || die(`파일이 없습니다: ${from(f)}`);

mkdirSync(join(out, "assets", "fonts"), { recursive: true });
copyFileSync(join(assets, "gsap.min.js"), join(out, "assets", "gsap.min.js"));
copyFileSync(join(assets, "fonts", "Hahmlet-Variable.woff2"), join(out, "assets", "fonts", "Hahmlet-Variable.woff2"));
copyFileSync(src, join(out, "대본.json"));
const bring = (f, name) => {
  const to = `assets/${name}${extname(f)}`;
  copyFileSync(from(f), join(out, to));
  return to;
};
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const lines = (s) => esc(s).replace(/\n/g, "<br>");
const r2 = (x) => Math.round(x * 100) / 100;

// 입체 건물: 바닥 격자 위치(x,y), 밑면(w,d), 높이(h)
const U = 62, C = Math.cos(Math.PI / 6), S = 0.5;
const pt = (x, y, z) => `${((x - y) * C * U).toFixed(1)},${((x + y) * S * U - z * U).toFixed(1)}`;
const poly = (pts, fill) => `<polygon points="${pts.join(" ")}" fill="${fill}"/>`;
const shades = [["#f3f9fd", "#9fcbe8", "#3990cf"], ["#f6fbf1", "#b9d9a0", "#68a242"], ["#fdf8f0", "#f0d3a6", "#d9ad6c"]];
const box = ({ x, y, w, d, h, c }, id) => {
  const [top, left, right] = shades[c];
  let g = poly([pt(x, y + d, h), pt(x + w, y + d, h), pt(x + w, y + d, 0), pt(x, y + d, 0)], left)
    + poly([pt(x + w, y, h), pt(x + w, y + d, h), pt(x + w, y + d, 0), pt(x + w, y, 0)], right)
    + poly([pt(x, y, h), pt(x + w, y, h), pt(x + w, y + d, h), pt(x, y + d, h)], top);
  for (let z = 0.4; z + 0.6 < h; z += 0.85) {
    for (let i = 0.25; i + 0.4 < w; i += 0.65)
      g += poly([pt(x + i, y + d, z + .5), pt(x + i + .4, y + d, z + .5), pt(x + i + .4, y + d, z), pt(x + i, y + d, z)], "#ffffff");
    for (let i = 0.25; i + 0.4 < d; i += 0.65)
      g += poly([pt(x + w, y + i, z + .5), pt(x + w, y + i + .4, z + .5), pt(x + w, y + i + .4, z), pt(x + w, y + i, z)], "#e6f3fb");
  }
  return `<g id="${id}">${g}</g>`;
};
// 뒤에서 앞 순서로 그린다. order 는 솟아오르는 순서.
const blocks = [
  { x: 0, y: 0, w: 2.2, d: 2.2, h: 5.6, c: 0, order: 0 }, { x: 3, y: 0, w: 2, d: 2.2, h: 3.4, c: 1, order: 2 },
  { x: 0, y: 3, w: 2.2, d: 2, h: 2.6, c: 2, order: 1 }, { x: 5.8, y: 0, w: 1.6, d: 2.2, h: 2.1, c: 0, order: 4 },
  { x: 3, y: 3, w: 2, d: 2, h: 1.9, c: 0, order: 3 }, { x: 0, y: 5.8, w: 2.2, d: 1.6, h: 1.4, c: 1, order: 5 },
  { x: 5.8, y: 3, w: 1.6, d: 2, h: 1.3, c: 2, order: 6 }, { x: 3, y: 5.8, w: 2, d: 1.6, h: 1.1, c: 2, order: 7 },
];
const ground = poly([pt(-.6, -.6, 0), pt(8, -.6, 0), pt(8, 8, 0), pt(-.6, 8, 0)], "#d9edf9");

let t = 0, html = "", anim = "", audio = "";
spec.장면.forEach((s, i) => {
  const voice = s.음성 && bring(s.음성, `voice-${i + 1}`);
  const voiceLen = voice ? length(join(out, voice)) : 0;
  const dur = r2(Math.max(Number(s.초) || 0, voiceLen ? voiceLen + 0.7 : 0) || 4);
  const id = `s${i + 1}`, start = r2(t);
  html += `
      <section id="${id}" class="clip scene" data-start="${start}" data-duration="${dur}" data-track-index="1" data-track-kind="graphics">
        <div class="in">${s.머리말 ? `\n          <p class="kicker">${lines(s.머리말)}</p>` : ""}
          <h1>${lines(s.제목)}</h1>${s.설명 ? `\n          <p class="body">${lines(s.설명)}</p>` : ""}${
    s.목록 ? `\n          <ul>${s.목록.map((x) => `<li><span class="li">${lines(x)}</span></li>`).join("")}</ul>` : ""}
        </div>
      </section>`;
  // 첫 장면은 첫 프레임부터 제목이 보여야 미리보기 그림으로 쓸 수 있다.
  if (i) anim += `
      tl.fromTo("#${id} .in > *", { y: 46, opacity: 0 }, { y: 0, opacity: 1, duration: 0.55, stagger: 0.14, ease: "power3.out" }, ${start});`;
  if (s.목록) anim += `
      tl.fromTo("#${id} li", { x: -36, opacity: 0 }, { x: 0, opacity: 1, duration: 0.45, stagger: 0.5, ease: "power3.out" }, ${r2(start + 0.5)});`;
  if (i < spec.장면.length - 1) anim += `
      tl.to("#${id} .in", { opacity: 0, duration: 0.25, ease: "power1.in" }, ${r2(start + dur - 0.27)});`;
  if (voice) audio += `
      <audio id="voice-${i + 1}" src="${voice}" data-start="${r2(start + 0.3)}" data-duration="${r2(voiceLen)}" data-track-index="2"></audio>`;
  t += dur;
});
const total = r2(t);
if (spec.배경음악) {
  const bgm = bring(spec.배경음악, "bgm");
  audio += `
      <audio id="bgm" src="${bgm}" data-start="0" data-duration="${Math.min(total, r2(length(join(out, bgm))))}" data-track-index="3" data-volume="${media.length > 1 ? 0.14 : 0.5}" data-fade-in="0.5" data-fade-out="1.5"></audio>`;
}
blocks.forEach((b, i) => {
  if (b.order === 0) return; // 첫 프레임부터 서 있는 건물
  const at = r2(0.1 + (b.order * total * 0.82) / blocks.length);
  anim += `
      tl.fromTo("#b${i}", { y: -130, opacity: 0 }, { y: 0, opacity: 1, duration: 0.7, ease: "bounce.out" }, ${at});`;
});

const css = wide
  ? `.in { left: 130px; top: 0; width: 900px; height: 1080px; justify-content: center; } h1 { font-size: 92px; } .kicker { font-size: 34px; } .body, li { font-size: 42px; }
      #city { left: 1010px; top: 130px; width: 860px; height: 820px; } #brand { left: 130px; top: 64px; font-size: 32px; }`
  : `.in { left: 120px; top: 372px; width: 760px; height: 560px; justify-content: flex-start; } h1 { font-size: 88px; } .kicker { font-size: 38px; } .body, li { font-size: 44px; }
      #city { left: 60px; top: 985px; width: 960px; height: 860px; } #brand { left: 120px; top: 296px; font-size: 36px; }`;

writeFileSync(join(out, "index.html"), `<!doctype html>
<html lang="ko">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=${W}, height=${H}" />
    <title>${esc(spec.제목 || "디와이119 영상")}</title>
    <script src="assets/gsap.min.js"></script>
    <style>
      @font-face { font-family: "Hahmlet"; src: url("assets/fonts/Hahmlet-Variable.woff2") format("woff2"); font-weight: 100 900; }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { width: ${W}px; height: ${H}px; overflow: hidden; background: #ffffff; }
      #root { position: relative; width: 100%; height: 100%; overflow: hidden; font-family: "Hahmlet"; color: #14264a; word-break: keep-all; background: #ffffff; }
      #brand, #city, .scene, .in { position: absolute; }
      .scene { inset: 0; }
      .in { display: flex; flex-direction: column; }
      #brand { font-weight: 800; }
      h1 { font-weight: 800; line-height: 1.24; letter-spacing: -0.02em; }
      .kicker { font-weight: 700; color: #086f92; margin-bottom: 18px; }
      .body { font-weight: 500; line-height: 1.5; margin-top: 30px; }
      ul { list-style: none; margin-top: 34px; display: flex; flex-direction: column; gap: 18px; align-items: flex-start; }
      li { font-weight: 700; line-height: 1.3; background: #e6f3fb; border-radius: 28px; padding: 16px 32px 20px; }
      ${css}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="${total}" data-width="${W}" data-height="${H}">
      <svg id="city" viewBox="-470 -370 940 890" aria-hidden="true">${ground}${blocks.map((b, i) => box(b, `b${i}`)).join("")}</svg>
      <div id="brand">${esc(spec.이름 || "디와이119")}</div>${html}${audio}
    </div>
    <script>
      window.__timelines = window.__timelines || {};
      const tl = gsap.timeline({ paused: true });${anim}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
`);
writeFileSync(join(out, "package.json"), JSON.stringify({ name: "dy119-video-project", private: true, type: "module" }, null, 2));
console.log(`만들었습니다: ${out} (${W}x${H}, ${total}초, 장면 ${spec.장면.length}개)
점검: cd "${out}" && npx -y hyperframes check
완성: cd "${out}" && npx -y hyperframes render --quality delivery --output "renders/${basename(out)}_v1.mp4"`);
