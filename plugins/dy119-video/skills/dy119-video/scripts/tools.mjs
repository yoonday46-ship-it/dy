#!/usr/bin/env node
// 영상 제작 도구 점검. --install 을 붙이면 빠진 것만 설치한다. (Windows / macOS / Linux)
import { spawnSync } from "node:child_process";
const install = process.argv.includes("--install");
const os = process.platform;
const win = os === "win32";
const run = (cmd, quiet = true) =>
  spawnSync(cmd, { shell: true, encoding: "utf8", stdio: quiet ? "pipe" : "inherit" });
const first = (cmd) => {
  const r = run(cmd);
  return r.status === 0 ? (r.stdout || r.stderr).trim().split("\n")[0].slice(0, 70) : null;
};
const py = first("python3 --version") ? "python3" : "python";
const pip = `${py} -m pip install -U${os === "linux" ? " --break-system-packages" : ""}`;
const pick = (w, m, l) => (win ? w : os === "darwin" ? m : l);

const tools = [
  ["Node.js 22.19+", "영상 엔진 실행", () => {
    const [a, b] = process.versions.node.split(".").map(Number);
    return a > 22 || (a === 22 && b >= 19) ? process.version : null;
  }, pick("winget install OpenJS.NodeJS.LTS", "brew install node", null)],
  ["FFmpeg", "영상 합치기, 분석", () => first("ffmpeg -version") && first("ffprobe -version"),
    pick("winget install Gyan.FFmpeg", "brew install ffmpeg", "sudo apt-get install -y ffmpeg")],
  ["하이퍼프레임스", "영상 만들기, 위스퍼 자막", () => first("npx -y hyperframes --version"), null],
  ["Python", "내려받기, 읽어 주는 목소리", () => first(`${py} --version`),
    pick("winget install Python.Python.3.12", "brew install python", "sudo apt-get install -y python3-pip")],
  ["yt-dlp", "참고 영상 받기", () => first(`${py} -m yt_dlp --version`), `${pip} "yt-dlp[default]"`],
  ["edge-tts", "한국어 목소리(선택)", () => first(`${py} -m edge_tts --version`), `${pip} edge-tts`],
];

let missing = 0;
for (const [name, use, check, how] of tools) {
  let v = check();
  if (!v && install && how) {
    console.log(`설치 중: ${name}`);
    run(how, false);
    v = check();
  }
  if (!v) missing++;
  console.log(`${v ? "있음" : "없음"}  ${name} - ${use}${v ? ` (${v})` : how ? `\n      설치: ${how}` : ""}`);
}
console.log(missing ? `\n빠진 도구 ${missing}개. 방금 설치했는데도 없음이면 앱을 껐다 켠 뒤 다시 점검하세요.` : "\n모두 준비됐습니다.");
process.exitCode = missing ? 1 : 0;
