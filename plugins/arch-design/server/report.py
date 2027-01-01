"""A4 세로 출력용 보고서. 바탕은 연하게, 글자는 진하게, 쪽마다 꽉 채운다."""
import base64, html, pathlib, shutil, subprocess, os, glob
import core, cost, drawings, law

AST = pathlib.Path(__file__).parent/"assets"
h = lambda x: html.escape(str(x))
b64 = lambda p: base64.b64encode(pathlib.Path(p).read_bytes()).decode()
FONT = "".join(f"@font-face{{font-family:Hahmlet;font-weight:{w};src:url(data:font/ttf;base64,{b64(AST/f'Hahmlet-{w}.ttf')})}}" for w in (500, 800))
CSS = FONT + """@page{size:A4;margin:0}*{box-sizing:border-box;margin:0}body{font:500 10.5pt/1.5 Hahmlet,'Noto Serif CJK KR',serif;color:#14212e;word-break:keep-all;-webkit-print-color-adjust:exact}
.p{width:210mm;height:296.8mm;padding:12mm 12mm 8mm;display:flex;flex-direction:column;gap:3.5mm;break-after:page;overflow:hidden}.p:last-child{break-after:auto}
footer{margin-top:auto;border-top:1px solid #8a96a0;padding-top:1.5mm;font-size:8.5pt;display:flex;justify-content:space-between}
h1{font-size:25pt;line-height:1.25;font-weight:800}h2{font-size:16pt;font-weight:800;border-bottom:2px solid #14212e;padding-bottom:1mm}h3{font-size:12pt;font-weight:800}
.lead{background:#eef4f9;padding:3mm 4.5mm;font-size:11.5pt}b{font-weight:800}
table{width:100%;border-collapse:collapse;font-size:9.8pt;line-height:1.4}th{background:#e3ecf4;font-weight:800;text-align:left}th,td{border:1px solid #9aa5af;padding:1.5mm 2mm;vertical-align:middle}.n{text-align:right;font-variant-numeric:tabular-nums}.c{text-align:center}
.ok{background:#ecf5e4}.warn{background:#fdf3d8}.bad{background:#fbe3dc;color:#8f1f14;font-weight:800}
figure{display:flex;flex-direction:column;min-height:0;min-width:0}figure img{flex:1;min-height:0;width:100%;object-fit:cover}figure svg{flex:1;min-height:0;width:100%;height:100%;border:1px solid #c5ccd2}.c3 img,.c3 svg{aspect-ratio:1.6;height:auto;flex:none}figcaption{font-size:9.5pt;padding-top:1mm}
.f{flex:1;min-height:0}.g{display:grid;gap:4mm;min-height:0}.grow{flex:1;min-height:0;display:grid}.grow>table{height:100%}.s{font-size:9pt}
.cost{flex:1;min-height:0;display:flex;flex-direction:column;gap:2mm}.cost table{font-size:9.2pt;line-height:1.3}.cost th,.cost td{padding:.9mm 2mm}.cost h3{font-size:11pt;line-height:1.3}.cost .lead{font-size:10.8pt;padding:2.2mm 4mm}.cost .s{font-size:8.5pt;line-height:1.4}.sum td{background:#ecf5e4;font-weight:800}"""
cls = lambda v: "ok" if v == "적합" else "bad" if v in ("부적합", "부족") else "warn" if "확인" in v else ""
ASK = {"건폐율": "한도 {L[bcr]:g}%를 해당 시·군 조례 원문에서 확인 (계획 {계획})", "용적률": "한도 {L[far]:g}%를 해당 시·군 조례 원문에서 확인 (계획 {계획})",
       "조경": "조례가 정한 조경 면적 비율을 확인해 배치에 반영", "직통계단": "층별 거실 면적에 따라 계단을 2개소 두어야 하는지 확인 (계획 {계획})",
       "도로": "도로 너비와 접한 길이를 현황측량으로 확인 (계획 {계획})", "채광 이격": "창이 있는 벽면의 채광 이격 거리를 따로 검토"}
sqm = lambda a: f"{a:,.1f}㎡ ({a/core.PY:,.0f}평)"


def tbl(rows, head=None, w=None, num=(), mark=None):
    cg = "<colgroup>"+"".join(f"<col style='width:{x}%'>" for x in w)+"</colgroup>" if w else ""
    hd = "<tr>"+"".join(f"<th class={'n' if i in num else 'x'}>{h(x)}</th>" for i, x in enumerate(head))+"</tr>" if head else ""
    return f"<table>{cg}{hd}"+"".join("<tr>"+"".join(f"<td class='{'n' if i in num else ''} {cls(x) if i == mark else ''}'>{h(x)}</td>" for i, x in enumerate(r))+"</tr>" for r in rows)+"</table>"


def img(p, cap=""):
    if not p or not pathlib.Path(p).is_file():
        return ""
    return f"<figure class=f><img src='data:image/jpeg;base64,{b64(p)}' alt='{h(cap)}'>"+(f"<figcaption>{h(cap)}</figcaption>" if cap else "")+"</figure>"


def chromium():
    c = [os.environ.get("CHROME_PATH"), "/opt/pw-browsers/chromium"]+[shutil.which(x) for x in ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge")]
    c += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    c += [os.path.join(os.environ.get(e, ""), x) for e in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") for x in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe")]
    return next((x for x in c if x and os.path.isfile(x)), None)


def to_pdf(src, out):
    exe = chromium()
    if not exe:
        return None
    subprocess.run([exe, "--headless", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=8000", f"--print-to-pdf={out}", pathlib.Path(src).as_uri()], check=True, capture_output=True, timeout=120)
    return out


def cost_page(blds, fi, opt, no):
    E = [cost.estimate(b, opt) for b in blds]; e = E[fi]; t = e["total"]; n0 = lambda v: f"{v:,.0f}"
    bars, x = "", 0
    for k, q, c in (("공사비", e["rows"][:2], "#a9c8e2"), ("설계·감리 등", e["rows"][2:5], "#cfe0b8"), ("예비비·세금", e["rows"][5:], "#f0d48c")):
        v = sum(r[1][1] for r in q)/t[1]; w = v*1860
        bars += f"<rect x='{x:.1f}' y='0' width='{w:.1f}' height='78' fill='{c}'/><text x='{x+w/2:.1f}' y='33' text-anchor='middle' font-size='23' font-weight='800'>{k}</text><text x='{x+w/2:.1f}' y='64' text-anchor='middle' font-size='24'>{v*100:.1f}%</text>"
        x += w
    lead = f"기준안의 총건축비는 <b>약 {cost.won(t[1])}</b>입니다." + (f" 단가와 비율에 따라 {cost.won(t[0])}에서 {cost.won(t[2])}까지 달라질 수 있습니다." if t[0] != t[2] else "") + f" 연면적 기준 평당 {n0(t[1]/(e['gfa']/core.PY))}만원이며, 토지비와 금융비는 들어 있지 않습니다."
    sc = (.8, .9, 1, 1.1, 1.2)
    cmp = [[b["name"]+(" (기준안)" if i == fi else ""), sqm(b["gfa"])]+[cost.won(v) for v in E[i]["total"]]+[n0(E[i]["total"][1]/(b["gfa"]/core.PY))] for i, b in enumerate(blds)]
    return (f"<div class=cost><h2>{no}. 건축비</h2><div class=lead>{lead}</div><svg viewBox='0 0 1860 78' style='width:100%;flex:none;font-family:Hahmlet' fill='#14212e' role=img aria-label='총건축비 구성'>{bars}</svg>"
            + "<h3>공사 면적과 평당 단가 (부가세 별도)</h3>" + tbl([[x["용도"], f"{x['면적']:,.1f}㎡"]+[n0(p) for p in x["단가"]]+[x["근거"]] for x in e["lines"]], ["용도", "공사 면적", *cost.LV, "근거(단위: 만원/평)"], [21, 12, 8, 8, 8, 43], (1, 2, 3, 4))
            + "<h3>항목별 금액 (만원)</h3><div class=grow>" + tbl([[k]+[n0(x) if x or k[:2] != "철거" else "미반영" for x in v]+[w] for k, v, w in e["rows"]]+[["총건축비"]+[n0(x) for x in t]+["토지비, 금융비, 지하층, 가구·인테리어 제외"]], ["항목", *cost.LV, "계산 근거"], [23, 13, 13, 13, 38], (1, 2, 3)).replace("<tr><td class=' '>총건축비", "<tr class=sum><td>총건축비") + "</div>"
            + "<h3>설계안별 총건축비</h3>" + tbl(cmp, ["설계안", "연면적", *cost.LV, "평당(만원)"], [27, 24, 13, 12, 12, 12], (2, 3, 4, 5))
            + "<h3>평당 공사비가 바뀔 때 기준안의 총건축비</h3>" + tbl([["총건축비"]+[cost.won(cost.estimate(blds[fi], opt, s)["total"][1]) for s in sc]], ["단가 변화"]+["기준" if s == 1 else f"{(s-1)*100:+.0f}%" for s in sc], [20]+[16]*5, range(1, 6))
            + "<div class=s>" + " ".join(h(x) for x in e["notes"]) + " 사업 초기 예산을 가늠하는 금액이므로, 계약 전에 시공사 두세 곳의 내역 견적으로 확인해야 합니다." + "</div></div>")


def build(proj, blds, scenes, fi, rd, out):
    """proj: 프로젝트 정보, blds: 건물들, fi: 최종안 번호, rd: 렌더 폴더."""
    B, b = blds[fi]["brief"], blds[fi]
    S, L, A = b["site"], B["limits"], B["site_area"]
    s = core.summary(b); R = lambda k: pathlib.Path(rd)/f"{k}.jpg"
    first = lambda *k: next((R(x) for x in k if R(x).is_file()), None)
    shot = lambda v: first(f"{fi}_{v}_final", f"{fi}_{v}_draft")
    bad = [c for c in b["checks"] if c["판정"] in ("부적합", "부족")]; ask = [c for c in b["checks"] if "확인" in c["판정"]]
    lead = f"{s['안']}을 기준안으로 정리했습니다. 대지 {sqm(A)}에 지상 {s['층수']}층, 연면적 {sqm(b['gfa'])} 규모입니다."
    lead += (" 먼저 풀어야 할 항목은 " + ", ".join(f"{c['항목']}({c['비고'].split(':')[0] if c['판정'] == '부족' else c['계획']})" for c in bad) + "입니다.") if bad else " 계산한 법규 항목에 저촉은 없습니다."
    lead += f" 조례 등 따로 확인할 항목이 {len(ask)}개 있습니다." if ask else ""
    P = []
    P.append(f"<div><h1>{h(proj['name'])}</h1><div>{h(proj.get('address') or '주소 미입력')} | 건축 기획설계 검토서 | {proj['date']}</div></div><div class=lead>{h(lead)}</div>"
             + (img(shot("street"), "거리에서 본 모습 (계획안 3D 모델을 렌더링한 그림)") or f"<figure class=f>{drawings.elevation(b, '정면도', 186, 130)}</figure>")
             + "<table>" + "".join(f"<tr><th style='width:15%'>{a}</th><td style='width:35%'>{h(x)}</td><th style='width:15%'>{c}</th><td>{h(y)}</td></tr>" for a, x, c, y in [
                 ("대지면적", sqm(A), "용도지역", B["zone"] or "확인 필요"), ("건축면적", sqm(b["cov"]), "건폐율", f"{s['건폐율_%']}% (한도 {L['bcr']:g}%)"),
                 ("연면적", sqm(b["gfa"]), "용적률", f"{s['용적률_%']}% (한도 {L['far']:g}%)"), ("규모", f"지상 {s['층수']}층, 높이 {s['높이_m']}m", "주차", f"{s['주차_계획']}대 (법정 {s['주차_법정']}대)"),
                 ("용도", ", ".join(dict.fromkeys(f["use"] for f in b["floors"])), "디자인", f"{s['디자인 톤']}" + (f", {b['households']}세대" if b["households"] and b["floors"][-1]["use"] != "단독주택" else ""))]) + "</table>")
    sat = proj.get("satellite")
    marks = ""
    if sat:
        half, c0 = sat["half"], 100/sat["half"]
        pts = " ".join(f"{100+x*c0:.2f},{100-y*c0:.2f}" for x, y in proj["polygon"])
        marks = f"<figure class=f><svg viewBox='0 0 200 200' preserveAspectRatio='xMidYMid slice'><image href='data:image/jpeg;base64,{b64(sat['path'])}' width=200 height=200 /><polygon points='{pts}' fill='#ffd84d' fill-opacity='.35' stroke='#d22' stroke-width='.9'/></svg><figcaption>위성사진과 대지 위치 ({'지적 경계' if proj['polygon_source'] == '지적도' else '대지 모양: '+h(proj['polygon_source'])}). 영상: Esri World Imagery</figcaption></figure>"
    info = [["소재지", proj.get("address") or "확인 필요", proj.get("geo_source") or "사용자 입력"], ["대지면적", sqm(A) + (f", 도로 후퇴 {S['back']:.1f}m 제외" if S["back"] else ""), proj["polygon_source"]],
            ["용도지역", B["zone"] or "확인 필요", proj["zone_source"]], ["전면 도로", f"{S['road_side']}쪽, 너비 {S['road_width']:g}m", proj["road_source"]]]
    if proj.get("price"):
        info.append(["개별공시지가", f"{int(float(proj['price'])):,}원/㎡", "브이월드 연속지적도"])
    P.append("<h2>1. 대지 분석</h2>" + marks + f"<figure class=f>{drawings.siteplan(b, scenes[fi], 186, 112 if sat else 200)}<figcaption>배치도. " + ("주변 건물과 도로: OpenStreetMap 기여자" if scenes[fi]["real_context"] else "주변 건물은 이해를 돕기 위한 가상 배경이며 실제 현황이 아닙니다.") + "</figcaption></figure>"
             + tbl(info, ["구분", "내용", "근거"], [17, 53, 30]))
    P.append("<h2>2. 법규 검토</h2>" + f"<figure class=f>{drawings.section(b, 186, 100)}<figcaption>정북 방향 단면. 파란 점선 안쪽에 건물이 들어가야 합니다.</figcaption></figure>"
             + "<div class=grow>" + tbl([[c["항목"], c["기준"], c["계획"], c["판정"], c["비고"]] for c in b["checks"]], ["항목", "기준", "계획", "판정", "근거·설명"], [13, 26, 18, 11, 32], mark=3) + "</div>")
    keys = ["1층", "층수", "높이_m", "건축면적_㎡", "연면적_㎡", "건폐율_%", "용적률_%", "세대수", "주차_계획", "주차_법정"]
    sm = [core.summary(x) for x in blds]; n = len(blds)
    nb = lambda x: f"{x:,.1f}" if isinstance(x, float) else str(x)
    if not any(x["세대수"] for x in sm):
        keys.remove("세대수")
    pic = lambda i: img(first(f"{i}_aerial_draft", f"{i}_aerial_final"), "") or f"<figure class=f>{drawings.elevation(blds[i], '정면도', 90, 62)}</figure>"
    pic2 = lambda i: img(first(f"{i}_street_draft", f"{i}_street_final"), "") or f"<figure class=f>{drawings.elevation(blds[i], '우측면도', 90, 62)}</figure>"
    grid = "".join(f"<div class=g style='grid-template-rows:25mm auto auto;gap:2mm'><div><h3>{h(x['name'])}{' (기준안)' if i == fi else ''}</h3><div class=s>{h(x['concept'])}</div></div>{pic2(i)}{pic(i)}</div>" for i, x in enumerate(blds))
    P.append(f"<h2>3. 설계안 비교</h2><div class='g c3' style='grid-template-columns:repeat({n},minmax(0,1fr))'>{grid}</div><div class=grow>"
             + tbl([[k.replace("_", "(")+(")" if "_" in k else "") if k not in ("주차_계획", "주차_법정") else k.replace("_", " ")+"(대)"]+[nb(x[k]) for x in sm] for k in keys]
                   + [["저촉·부족"]+[", ".join(c["항목"] for c in x["법규"] if c["판정"] in ("부적합", "부족")) or "없음" for x in sm]], ["비교 항목"]+[x["name"] for x in blds], num=range(1, n+1)) + "</div>")
    # 같은 모양이 이어지는 층은 묶는다
    grp = []
    for f in b["floors"]:
        if grp and f["no"] > 2 and f["poly"].symmetric_difference(grp[-1][-1]["poly"]).area < .5 and f["use"] == grp[-1][-1]["use"] and grp[-1][0]["no"] > 1:
            grp[-1].append(f)
        else:
            grp.append([f])
    for i in range(0, len(grp), 2):
        q = grp[i:i+2]
        name = lambda g: f"{g[0]['no']}층" if len(g) == 1 else f"{g[0]['no']}~{g[-1]['no']}층"
        P.append(f"<h2>4. 평면도 ({', '.join(name(g) for g in q)})</h2>" + "".join(f"<figure class=f>{drawings.plan(b, g[0], 186, 118 if len(q) == 2 else 180)}<figcaption><b>{name(g)}</b> {h(g[0]['use'])}, 층마다 {sqm(g[0]['area'])}, 층고 {g[0]['h']:g}m</figcaption></figure>" if len(g) > 1 else
                 f"<figure class=f>{drawings.plan(b, g[0], 186, 118 if len(q) == 2 else 180)}<figcaption><b>{name(g)}</b> {h(g[0]['use'])}, {sqm(g[0]['area'])}, 층고 {g[0]['h']:g}m</figcaption></figure>" for g in q)
                 + ("" if len(q) == 2 else tbl([[f"{f['no']}층", f["use"], f"{f['area']:,.1f}", f"{f['area']/core.PY:,.1f}", f"{f['h']:g}"] for f in b["floors"]], ["층", "용도", "바닥면적(㎡)", "평", "층고(m)"], num=(2, 3, 4))))
    P.append("<h2>5. 입면도</h2><div class='g f' style='grid-template-rows:1.15fr 1fr 1fr'>" + "".join(f"<figure>{drawings.elevation(b, x, 186, hh)}<figcaption><b>{x}</b></figcaption></figure>" for x, hh in (("정면도", 88), ("우측면도", 74), ("배면도", 74))) + "</div>")
    v = [(shot("dusk"), "저녁 모습. 실내조명을 켠 상태"), (shot("aerial"), "조감도. 주변 건물과의 높이 관계")]
    if any(x for x, _ in v):
        P.append("<h2>6. 실사 렌더링</h2>" + "".join(img(*x) for x in v if x[0]) + "<div class=s>렌더링은 계획안의 치수를 그대로 쓴 3D 모델을 빛 추적 방식으로 그린 것입니다. 재료의 색과 나무, 주변 건물의 창은 분위기를 보기 위한 표현입니다."
                 + ("" if scenes[fi]["real_context"] else " 주변 건물은 가상 배경입니다.") + "</div>")
    rn = any(x for x, _ in v)
    P.append(cost_page(blds, fi, proj.get("cost"), 7 if rn else 6))
    todo = [[c["항목"], c["판정"], ASK.get(c["항목"], c["비고"]).format(L=L, 계획=c["계획"])] for c in bad+ask]
    todo += [["자료", "확인 필요", x] for x in proj.get("notes", []) + s["안내"]]
    todo += [["지구단위계획", "확인 필요", "토지이음(eum.go.kr)에서 지구단위계획, 높이·용도 제한, 정비구역 여부 확인"], ["측량·지반", "확인 필요", "경계복원측량, 현황측량, 지반조사로 실제 경계와 높낮이 확인"],
             ["소방·장애인 편의", "확인 필요", "용도와 면적이 확정되면 소방시설, 장애인 편의시설, 에너지 기준 검토"]]
    P.append("<h2>"+str(8 if rn else 7)+". 확인할 사항</h2><div class=lead>이 검토서는 사업 초기 판단을 돕는 기획 자료입니다. 인허가 도서가 아니며, 건축사의 설계와 허가권자의 확인을 거쳐야 합니다.</div><div class=grow>" + tbl(todo, ["항목", "상태", "내용"], [20, 14, 66], mark=1)
             + "</div><h3>계산에 쓴 기준</h3>" + tbl([["건폐율·용적률", L["basis"]], ["정북 일조", "건축법 시행령 제86조: 높이 10m 이하 1.5m, 10m를 넘는 부분은 높이의 1/2"],
             ["주차", "주차장법 시행령 별표 1의 국가 기준. 해당 시·군 조례가 우선"], ["경계선 이격", f"{max(B.get('setback', 1), .5):g}m (설정값)"],
             ["반영하지 않은 것", "지하층, 옥탑, 승강기 기계실, 조경 면적 산정, 가로구역별 높이, 공개공지"]], w=[20, 80]))
    N = len(P)
    doc = f"<!DOCTYPE html><html lang=ko><meta charset=utf-8><title>{h(proj['name'])}</title><style>{CSS}</style>" + "".join(f"<section class=p>{x}<footer><span>기획 검토용 자료입니다. 인허가와 계약 전 건축사 확인이 필요합니다.</span><span>{i} / {N}</span></footer></section>" for i, x in enumerate(P, 1))
    doc = doc.replace("㎡", "m²")       # 함렛에 ㎡ 글자가 없어 m²로 찍는다
    t = pathlib.Path(out).with_suffix(".html"); t.write_text(doc, "utf-8")
    pdf = to_pdf(t, out)
    return (pdf, t)
