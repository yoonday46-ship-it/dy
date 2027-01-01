#!/usr/bin/env python3
"""report.json을 검사하고 A4 PDF, HTML, 교차 확인용 문장을 만든다."""
import argparse, html, json, re, shutil, sys, tempfile, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
FONT_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/hahmlet/Hahmlet%5Bwght%5D.ttf"
CACHE = Path.home() / ".cache" / "research-agent" / "fonts"
RESULTS = {"확인", "차이 있음", "단일 출처", "미확인"}
CITE = re.compile(r"\[(\d+)\]")
DATES = re.compile(r"\d+\s*(?:년|월|일|분기|주차)|(?:19|20)\d{2}(?!\d)")
BAR = "#2a78d6"


def check(d, base):
    err = []
    for key in ("title", "date", "summary", "questions", "checks", "unverified", "sources"):
        if key not in d:
            err.append(f"'{key}' 항목이 없습니다")
    if err:
        return err
    ids, used = [s.get("id") for s in d["sources"]], set()
    if len(ids) != len(set(ids)):
        err.append("출처 번호가 겹칩니다")
    for s in d["sources"]:
        for k in ("id", "title", "publisher", "date", "url", "kind", "opened"):
            if k not in s:
                err.append(f"출처 {s.get('id')}: '{k}'가 없습니다")
        if not re.match(r"https?://", s.get("url", "")):
            err.append(f"출처 {s.get('id')}: 주소는 http(s)로 시작해야 합니다")

    def text(where, t, need=True):
        cites = {int(c) for c in CITE.findall(t)}
        used.update(cites)
        for c in cites - set(ids):
            err.append(f"{where}: 출처 [{c}]가 목록에 없습니다")
        if need and not cites and re.search(r"\d", DATES.sub("", t)):
            err.append(f"{where}: 숫자에 출처가 없습니다 -> {t[:50]}")

    def refs(where, item, need=True):
        item.setdefault("source", [])
        used.update(item["source"])
        if need and not item["source"]:
            err.append(f"{where}: 출처(source)가 없습니다")
        for c in set(item["source"]) - set(ids):
            err.append(f"{where}: 출처 [{c}]가 목록에 없습니다")

    for i, t in enumerate(d["summary"], 1):
        text(f"핵심 결론 {i}", t)
    for i, q in enumerate(d["questions"], 1):
        for j, b in enumerate(q["blocks"], 1):
            w, kind = f"질문 {i}의 {j}번째 내용", b.get("type")
            if kind == "text":
                text(w, b["text"])
                continue
            if kind not in ("chart", "table", "image", "video"):
                err.append(f"{w}: 모르는 종류 '{kind}'")
                continue
            if not b.get("title"):
                err.append(f"{w}: 제목이 없습니다")
            refs(w, b, need=not b.get("ai"))
            if kind == "chart":
                if b.get("kind") not in ("bar", "line"):
                    err.append(f"{w}: 차트는 bar 또는 line입니다")
                rows = b.get("rows", [])
                if len(rows) < 2 or any(len(r) != 2 or isinstance(r[1], bool) or not isinstance(r[1], (int, float)) or r[1] < 0 for r in rows):
                    err.append(f"{w}: 차트에는 [이름, 0 이상의 숫자]가 2개 이상 필요합니다")
            elif kind == "table" and any(len(r) != len(b["head"]) for r in b["rows"]):
                err.append(f"{w}: 표의 칸 수가 제목 줄과 다릅니다")
            elif kind == "image" and not (base / b.get("file", "")).is_file():
                err.append(f"{w}: 그림 파일이 없습니다 {b.get('file')}")
            elif kind == "video" and not re.match(r"https?://", b.get("url", "")):
                err.append(f"{w}: 영상 주소가 올바르지 않습니다")
    if not d["checks"]:
        err.append("교차 확인(checks)이 비어 있습니다")
    for i, c in enumerate(d["checks"], 1):
        w = f"교차 확인 {i}"
        if c.get("result") not in RESULTS:
            err.append(f"{w}: 결과는 {', '.join(sorted(RESULTS))} 중 하나입니다")
        refs(w, c, need=c.get("result") != "미확인")
        if c.get("result") in ("확인", "차이 있음") and len(set(c["source"])) < 2:
            err.append(f"{w}: '{c['result']}'에는 서로 다른 출처 2곳이 필요합니다")
    for s in set(ids) - used:
        err.append(f"출처 [{s}]가 본문에서 쓰이지 않았습니다")
    return err


def num(v):
    return f"{v:,.10g}" if isinstance(v, float) else f"{v:,}"


def width(s, px):
    return sum(px if ord(c) > 0x2E80 or c in "%㎡$" else px * 0.66 for c in s)


def chart(b):
    """값 하나짜리 막대 또는 선 차트를 SVG로 그린다."""
    e, unit, rows = html.escape, b.get("unit", ""), b["rows"]
    top = max(v for _, v in rows) or 1
    T = 'font-family="Hahmlet, serif" font-size="14" fill="#111827"'
    out = []
    if b["kind"] == "bar":
        left = min(max(width(str(n), 14) for n, _ in rows) + 12, 190)
        right = max(width(num(v) + unit, 14) for _, v in rows) + 16
        h, span = len(rows) * 32 + 6, 460 - left - right
        for i, (n, v) in enumerate(rows):
            y, w = i * 32 + 6, span * v / top
            r = min(4, w)
            out.append(f'<text x="{left-8:.1f}" y="{y+16}" text-anchor="end" {T}>{e(str(n))}</text>'
                       f'<path d="M{left:.1f} {y}h{w-r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{20-2*r:.1f}q0 {r:.1f} -{r:.1f} {r:.1f}h-{w-r:.1f}z" fill="{BAR}"><title>{e(str(n))}: {num(v)}{e(unit)}</title></path>'
                       f'<text x="{left+w+7:.1f}" y="{y+16}" font-weight="700" {T}>{num(v)}{e(unit)}</text>')
        out.append(f'<path d="M{left:.1f} 0V{h}" stroke="#6b7280"/>')
    else:
        h, n = 210, len(rows)
        pts = [(40 + 380 * i / (n - 1), 170 - 130 * v / top) for i, (_, v) in enumerate(rows)]
        out.append('<path d="M20 170H440" stroke="#6b7280"/>')
        out.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{BAR}" stroke-width="2"/>')
        peak, step = max(range(n), key=lambda i: rows[i][1]), max(1, -(-n // 7))
        for i, ((x, y), (name, v)) in enumerate(zip(pts, rows)):
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{BAR}" stroke="#fff" stroke-width="2"><title>{e(str(name))}: {num(v)}{e(unit)}</title></circle>')
            if (n - 1 - i) % step == 0:
                out.append(f'<text x="{x:.1f}" y="192" text-anchor="middle" {T}>{e(str(name))}</text>')
            if n <= 5 or i in (0, n - 1, peak):
                out.append(f'<text x="{x:.1f}" y="{y-12:.1f}" text-anchor="middle" font-weight="700" {T}>{num(v)}{e(unit)}</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 {h}" role="img" aria-label="{e(b["title"])}">{"".join(out)}</svg>'


def font_dir():
    f = CACHE / "Hahmlet.ttf"
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        try:
            data = urllib.request.urlopen(FONT_URL, timeout=60).read()
        except OSError as x:
            sys.exit(f"함렛 글꼴을 내려받지 못했습니다({x}). Hahmlet.ttf를 {CACHE}에 넣고 다시 실행하세요.")
        f.write_bytes(data)
    return CACHE


def make_pdf(d, base, out, pages):
    try:
        import typst
    except ImportError:
        sys.exit("typst가 없습니다. 먼저 실행하세요: pip install typst")
    fonts = [str(font_dir())]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copy(ASSETS / "report.typ", tmp)
        n = 0
        for q in d["questions"]:
            for b in q["blocks"]:
                n += 1
                if b["type"] == "chart":
                    b["svg"] = f"c{n}.svg"
                    (tmp / b["svg"]).write_text(chart(b), encoding="utf-8")
                elif b["type"] == "image":
                    b["copy"] = f"i{n}{Path(b['file']).suffix.lower()}"
                    shutil.copy(base / b["file"], tmp / b["copy"])
        (tmp / "data.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

        def render(size):
            r = typst.compile(str(tmp / "report.typ"), format="png", ppi=10, font_paths=fonts, sys_inputs={"size": f"{size:.2f}"})
            return len(r) if isinstance(r, list) else 1

        lo, hi = 8.5, 13.0
        least = render(lo)
        target = pages or least
        if least > target:
            sys.exit(f"내용이 많아 {target}쪽에 들어가지 않습니다(가장 작은 글자로 {least}쪽). 내용을 줄이거나 --pages {least}로 실행하세요.")
        if render(hi) <= target:
            lo = hi
        while hi - lo > 0.05:
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if render(mid) <= target else (lo, mid)
        typst.compile(str(tmp / "report.typ"), output=str(out / "report.pdf"), font_paths=fonts, sys_inputs={"size": f"{lo:.2f}"})
        made = render(lo)
        if made < target:
            print(f"알림: 내용이 적어 {target}쪽이 아니라 {made}쪽으로 만들었습니다")
        return made, lo


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Hahmlet:wght@450;700;800&display=swap');
:root{color-scheme:light}*{box-sizing:border-box}
body{margin:0;background:#fff;color:#111827;font:450 17px/1.75 Hahmlet,serif;word-break:keep-all;overflow-wrap:anywhere}
main{max-width:1040px;margin:auto;padding:24px 20px 64px}
header{background:#f1f6fb;border-bottom:3px solid #163a63;padding:28px 24px}
h1,h2{color:#163a63;font-weight:800;line-height:1.35;text-wrap:balance}h1{margin:0;font-size:clamp(28px,5vw,42px)}
h2{margin:48px 0 16px;padding-bottom:8px;border-bottom:1px solid #b9cbdd;font-size:24px}
header p{margin:8px 0 0}p{max-width:72ch}li{margin:6px 0}a{color:#163a63}sup a{font-weight:700;text-decoration:none}
.figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:28px 36px;margin-top:20px}
figure{margin:0;min-width:0}figcaption{font-weight:700;color:#163a63;margin-bottom:10px}svg,img{width:100%;max-width:560px;height:auto}
@media(min-width:900px){.q{display:grid;grid-template-columns:1fr 1fr;column-gap:40px}.q h2,.q .many{grid-column:1/-1}.q .figs{grid-template-columns:1fr;margin-top:16px}.q .many.figs{grid-template-columns:1fr 1fr}}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;border-top:2px solid #163a63;font-size:16px}
th{background:#f1f6fb}th,td{padding:9px 12px;border-bottom:1px solid #b9cbdd;text-align:left;vertical-align:top;overflow-wrap:break-word;min-width:5.5em}
small{font-size:14px}details{font-size:15px;margin-top:6px}summary{cursor:pointer}.src li{font-size:15px}
"""


def make_html(d, base, out):
    e = html.escape

    def rich(t):
        # 출처 번호가 앞 어절과 떨어져 다음 줄로 가지 않게 한다
        return CITE.sub(r'<sup><a href="#s\1">[\1]</a></sup>', re.sub(r" +(?=\[\d+\])|(?<=\])(?=\[\d)", "\u2060", e(str(t))))

    def refs(b):
        return rich("".join(f"[{i}]" for i in b["source"]))

    def table(head, rows):
        return ('<div class="scroll"><table><thead><tr>' + "".join(f"<th>{rich(c)}</th>" for c in head) + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(f"<td>{rich(c)}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table></div>")

    def figure(b):
        foot = f"<small>출처 {refs(b)}</small>" if b["source"] else ""
        if b["type"] == "chart":
            body = chart(b) + "<details><summary>숫자로 보기</summary>" + table(["항목", "값"], [[n, num(v) + b.get("unit", "")] for n, v in b["rows"]]) + "</details>"
        elif b["type"] == "table":
            body = table(b["head"], b["rows"])
        elif b["type"] == "image":
            (out / "images").mkdir(exist_ok=True)
            name = Path(b["file"]).name
            shutil.copy(base / b["file"], out / "images" / name)
            body = f'<img src="images/{e(name)}" alt="{e(b["title"])}" loading="lazy">'
            foot = "<small>AI로 만든 그림</small>" if b.get("ai") else foot
        else:
            when = f' ({e(b["time"])}부터)' if b.get("time") else ""
            body = f'<p><a href="{e(b["url"])}" rel="noopener">영상 보기</a>{when}</p>'
        return f'<figure><figcaption>{rich(b["title"])}</figcaption>{body}{foot}</figure>'

    p = [f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>{e(d["title"])}</title><style>{CSS}</style></head><body><main><header><h1>{e(d["title"])}</h1>']
    if d.get("subtitle"):
        p.append(f'<p>{e(d["subtitle"])}</p>')
    p.append(f'<p><small>조사 일자 {e(d["date"])}</small></p></header><h2>핵심 결론</h2><ul>' + "".join(f"<li>{rich(s)}</li>" for s in d["summary"]) + "</ul>")
    for i, q in enumerate(d["questions"], 1):
        p.append(f'<section class="q"><h2>{i}. {rich(q["q"])}</h2><div>' + "".join(f'<p>{rich(b["text"])}</p>' for b in q["blocks"] if b["type"] == "text") + "</div>")
        figs = [figure(b) for b in q["blocks"] if b["type"] != "text"]
        p.append((f'<div class="figs{" many" if len(figs) > 1 else ""}">{"".join(figs)}</div>' if figs else "") + "</section>")
    p.append("<h2>교차 확인</h2>" + table(["확인한 내용", "결과", "근거"], [[c["claim"], c["result"], c.get("note", "") + " " + "".join(f"[{i}]" for i in c["source"])] for c in d["checks"]]))
    if d["unverified"]:
        p.append("<h2>확인하지 못한 것</h2><ul>" + "".join(f"<li>{rich(u)}</li>" for u in d["unverified"]) + "</ul>")
    p.append('<h2>출처</h2><ul class="src">' + "".join(
        f'<li id="s{s["id"]}"><b>[{s["id"]}]</b> {e(s["publisher"])}, <a href="{e(s["url"])}" rel="noopener">{e(s["title"])}</a> ({e(s["date"])}, {e(s["kind"])}{"" if s["opened"] else ", 원문 미열람"})</li>'
        for s in d["sources"]) + "</ul></main></body></html>")
    (out / "report.html").write_text("".join(p), encoding="utf-8")


def make_crosscheck(d, out):
    lines = ["아래 주장들을 하나씩 사실 확인해 줘. 내 말이 맞다고 가정하지 말고, 웹에서 1차 출처를 직접 찾아 확인해 줘.",
             "주장마다 확인 / 틀림 / 기준이 다름 / 확인 불가 중 하나로 답하고, 근거 문장과 주소, 기준일을 적어 줘. 근거를 못 찾으면 추측하지 말고 확인 불가라고 해.", ""]
    claims = d["summary"] + [c["claim"] for c in d["checks"]]
    lines += [f"{i}. {CITE.sub('', c).strip()}" for i, c in enumerate(claims, 1)]
    (out / "crosscheck.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("report", type=Path)
    a.add_argument("--out", type=Path, default=Path("out"))
    a.add_argument("--pages", type=int, help="A4 쪽수")
    a = a.parse_args()
    d, base = json.loads(a.report.read_text(encoding="utf-8")), a.report.resolve().parent
    err = check(d, base)
    if err:
        sys.exit("보고서를 만들지 않았습니다. 고칠 곳:\n- " + "\n- ".join(err))
    a.out.mkdir(parents=True, exist_ok=True)
    make_html(d, base, a.out)
    make_crosscheck(d, a.out)
    pages, size = make_pdf(d, base, a.out, a.pages)
    print(f"완성: {a.out}/report.pdf (A4 {pages}쪽, 본문 {size:.1f}pt), report.html, crosscheck.txt")


if __name__ == "__main__":
    main()
