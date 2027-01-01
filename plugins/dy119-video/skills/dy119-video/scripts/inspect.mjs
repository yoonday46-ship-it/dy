#!/usr/bin/env node
// 영상 분석과 검수. 길이, 화면 전환, 소리 크기, 검은 화면을 재고 장면 모음 그림을 만든다.
// 사용: node inspect.mjs 영상.mp4 [결과폴더]
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync } from "node:fs";
import { basename, extname, join } from "node:path";
const [file, outDir = "분석"] = process.argv.slice(2);
if (!file || !existsSync(file)) { console.error("사용: node inspect.mjs 영상.mp4 [결과폴더]"); process.exit(1); }
const ff = (...a) => {
  const r = spawnSync("ffmpeg", ["-hide_banner", "-nostdin", ...a], { encoding: "utf8", maxBuffer: 1 << 28 });
  if (r.error || r.status !== 0) { console.error((r.error?.message || r.stderr).slice(-600)); process.exit(1); }
  return r.stderr;
};
const p = spawnSync("ffprobe", ["-v", "error", "-show_format", "-show_streams", "-of", "json", file], { encoding: "utf8" });
if (p.status !== 0) { console.error(p.stderr || p.error?.message); process.exit(1); }
const info = JSON.parse(p.stdout);
const v = info.streams.find((s) => s.codec_type === "video");
const a = info.streams.find((s) => s.codec_type === "audio");
if (!v) { console.error("화면이 없는 파일입니다."); process.exit(1); }
const dur = Number(info.format.duration);
const [n, d] = v.avg_frame_rate.split("/").map(Number);

const scan = ff("-i", file, "-an", "-vf", "blackdetect=d=0.3:pix_th=0.05,select='gt(scene,0.25)',showinfo", "-f", "null", "-");
const cuts = [...scan.matchAll(/pts_time:([\d.]+)/g)].map((m) => +(+m[1]).toFixed(2));
const black = [...scan.matchAll(/black_start:([\d.]+) black_end:([\d.]+)/g)].map((m) => `${m[1]}~${m[2]}초`);
let sound = "없음";
if (a) {
  const s = ff("-i", file, "-vn", "-af", "ebur128=peak=true,silencedetect=n=-45dB:d=1.5", "-f", "null", "-");
  const tail = s.slice(s.lastIndexOf("Summary:"));
  const quiet = [...s.matchAll(/silence_start: ([\d.]+)/g)].map((m) => `${(+m[1]).toFixed(1)}초`);
  sound = `${tail.match(/I:\s+(-?[\d.]+|-inf)/)?.[1]} LUFS, 최고 ${tail.match(/Peak:\s+(-?[\d.]+|-inf)/)?.[1]} dBFS, 1.5초 넘게 조용한 곳: ${quiet.join(", ") || "없음"}`;
}
mkdirSync(outDir, { recursive: true });
const name = basename(file, extname(file));
const sheet = join(outDir, `${name}_장면모음.png`);
const open = join(outDir, `${name}_첫3초.png`);
const cell = v.width > v.height ? "scale=480:-2" : "scale=270:-2";
ff("-y", "-i", file, "-vf", `fps=${20 / dur},${cell},tile=5x4:padding=8:color=white`, "-frames:v", "1", "-update", "1", sheet);
ff("-y", "-t", "3", "-i", file, "-vf", `fps=2,${cell},tile=6x1:padding=8:color=white`, "-frames:v", "1", "-update", "1", open);
console.log(JSON.stringify({
  파일: file, 길이: `${dur.toFixed(2)}초`, 크기: `${v.width}x${v.height}`, 초당프레임: +(n / d).toFixed(2), 코덱: v.codec_name,
  화면전환: { 횟수: cuts.length, 평균간격: `${(dur / (cuts.length + 1)).toFixed(1)}초`, 시각: cuts.slice(0, 60) },
  검은화면: black.length ? black : "없음", 소리: sound, 그림: [sheet, open],
}, null, 2));
