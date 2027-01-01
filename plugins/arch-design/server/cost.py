"""건축비 개략 산정. 금액 단위는 만원, 단가는 만원/평(3.305785㎡), 부가세 별도.
단가는 2027. 1. 1.에 웹 검색으로 찾은 공개 자료의 값이다. 한국부동산원 단가표는 원문이 아니라 인용한 글로 확인했다."""
import math
import law

PY = 3.305785
LV = ("낮음", "기준", "높음")
REB = "한국부동산원 건물신축단가표(2025년도, 재인용)"
# 용도: (낮음, 기준, 높음, 근거). 기준은 시장 자료 범위의 가운데 값이다.
UNIT = {
    "근린생활시설": (635, 900, 1100, f"낮음 {REB} 192만원/㎡, 기준 2026년 민간 글의 시세 850~950만원, 높음 공사비 계산기 상한"),
    "업무시설": (700, 800, 900, "공사비 계산기(2024년 단가) 700~900만원"),
    "다가구주택": (688, 800, 850, f"낮음 {REB} 208만원/㎡, 기준·높음 2026년 민간 글의 빌라 시세 750~850만원"),
    "다세대주택": (679, 800, 850, f"낮음 {REB} 206만원/㎡, 기준·높음 2026년 민간 글의 빌라 시세 750~850만원"),
    "단독주택": (600, 700, 800, "공사비 계산기(2024년 단가) 철근콘크리트 600~800만원"),
    "창고시설": (285, 550, 700, f"낮음 {REB} 86만원/㎡, 기준·높음 공사비 계산기(2024년 단가) 400~700만원"),
    "공장": (348, 450, 550, f"낮음 {REB} 105만원/㎡, 기준·높음 공사비 계산기(2024년 단가) 350~550만원")}
BORROW = "업무시설"     # 자료를 못 찾은 용도는 이 단가를 빌려 쓰고 '단가 확인 필요'로 알린다
RATE = {  # (낮음, 기준, 높음), 근거
    "설계비": ((.03, .045, .06), "공사비의 3~6%"), "감리비": ((.01, .02, .03), "공사비의 1~3%"),
    "인입·측량·허가·보험": ((.03,)*3, "공사비의 3%로 가정"), "예비비": ((.05,)*3, "공사비의 5%로 가정"),
    "취득세 등": ((.0316,)*3, "신축(원시취득) 3.16%"), "부가가치세": ((.10,)*3, "공사·설계·감리비의 10%")}
OPEN = .5               # 지붕만 있는 1층(필로티)은 공사 면적의 절반으로 본다(가정)
KEYS = {"unit_py", "demolition", "civil", "design_rate", "supervision_rate", "etc_rate", "reserve_rate"}
R = lambda x: math.floor(x+.5)


def options(o):
    """사용자가 준 견적·비율을 검사한다."""
    o = {k: v for k, v in (o or {}).items() if v not in (None, "")}
    if set(o)-KEYS:
        raise ValueError("건축비 항목 이름을 알 수 없습니다: " + ", ".join(sorted(set(o)-KEYS)) + ". 가능한 이름: " + ", ".join(sorted(KEYS)))
    for k, v in o.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or (k == "unit_py" and not 100 <= v <= 10000) or (k.endswith("_rate") and v > 50):
            raise ValueError(f"건축비 값이 올바르지 않습니다: {k}={v}. 금액은 만원, unit_py는 평당 만원, 비율은 %로 적습니다.")
    return o


def estimate(b, opt=None, scale=1.0):
    """건물 하나의 건축비. scale은 공사 단가를 바꿔 보는 배율."""
    o = options(opt); area = {}
    main = b["floors"][-1]["use"]
    for f in b["floors"]:
        u = main if f["use"] == "필로티 주차장" else f["use"]
        area[u] = area.get(u, 0)+f["area"]
    g = b["floors"][0]; op = max(0, g["poly"].area-g["enc"].area)
    notes, lines = [], []

    def unit(u):
        if o.get("unit_py"):
            return (o["unit_py"],)*3, "사용자 입력 단가"
        if u in UNIT:
            return UNIT[u][:3], UNIT[u][3]
        notes.append(f"{u}은 공개 단가를 찾지 못해 {BORROW} 단가를 빌려 썼습니다. 실제와 크게 다를 수 있어 시공사 견적이 꼭 필요합니다.")
        return UNIT[BORROW][:3], f"단가 확인 필요({BORROW} 단가를 빌려 씀)"
    for u, a in area.items():
        p, src = unit(u); lines.append({"용도": u, "면적": a, "단가": p, "근거": src})
    if op > 1:
        p = next(x["단가"] for x in lines if x["용도"] == (main if g["use"] == "필로티 주차장" else g["use"]))
        lines.append({"용도": "1층 필로티(지붕만 있는 곳)", "면적": op*OPEN, "단가": p, "근거": f"수평투영 {op:,.1f}㎡의 50%로 가정"})
    for x in lines:
        x["금액"] = [R(x["면적"]/PY*p*scale) for p in x["단가"]]
    C = [sum(x["금액"][i] for x in lines) for i in range(3)]
    D = [R(o.get("demolition", 0)+o.get("civil", 0))]*3
    rate = {k: list(v[0]) for k, v in RATE.items()}; why = {k: v[1] for k, v in RATE.items()}
    for k, n in (("design_rate", "설계비"), ("supervision_rate", "감리비"), ("etc_rate", "인입·측량·허가·보험"), ("reserve_rate", "예비비")):
        if k in o:
            rate[n] = [o[k]/100]*3; why[n] = f"사용자 입력 {o[k]:g}%"
    it = lambda n, base: [R(base[i]*rate[n][i]) for i in range(3)]
    add = lambda *v: [sum(t) for t in zip(*v)]
    W = add(C, D); ds, sv, et, rs = it("설계비", W), it("감리비", W), it("인입·측량·허가·보험", W), it("예비비", W)
    tx, vat = it("취득세 등", add(W, ds, sv, et)), it("부가가치세", add(W, ds, sv))
    rows = [["건축공사비", C, "용도별 면적 × 평당 단가"], ["철거·토목·흙막이", D, "사용자 입력" if D[0] else "미반영. 기존 건물과 지반을 보고 견적 필요"], ["설계비", ds, why["설계비"]], ["감리비", sv, why["감리비"]],
            ["인입·측량·허가·보험", et, why["인입·측량·허가·보험"]], ["예비비", rs, why["예비비"]], ["취득세 등", tx, why["취득세 등"]], ["부가가치세", vat, why["부가가치세"]]]
    if any(u in law.HOUSING for u in area):
        notes.append("전용면적 85㎡ 이하 주택은 공사비와 설계비의 부가가치세가 면제될 수 있습니다. 여기서는 모두 과세로 계산했으므로 세무사에게 확인하십시오.")
    if not D[0]:
        notes.append("기존 건물 철거비, 흙막이, 말뚝, 옹벽 같은 토목 비용은 넣지 않았습니다.")
    return {"lines": lines, "rows": rows, "total": add(*(r[1] for r in rows)), "rate": rate, "gfa": b["gfa"], "notes": notes, "custom": bool(o.get("unit_py"))}


def won(m):
    """만원 → 읽기 쉬운 금액."""
    return f"{m/10000:,.1f}억원" if m >= 10000 else f"{m:,.0f}만원"


def summary(b, opt=None):
    e = estimate(b, opt); t = e["total"]
    return {"안": b["name"], "총건축비_만원": dict(zip(LV, t)), "건축공사비_만원": dict(zip(LV, e["rows"][0][1])), "연면적 평당 총건축비_만원": R(t[1]/(b["gfa"]/PY)),
            "항목_기준_만원": {r[0]: r[1][1] for r in e["rows"]}, "단가 근거": {x["용도"]: f"평당 {'~'.join(f'{p:,.0f}' for p in dict.fromkeys(x['단가']))}만원. {x['근거']}" for x in e["lines"]},
            "포함하지 않은 것": "토지비, 금융비, 지하층, 가구·인테리어", "알림": e["notes"]}


def excel(blds, opt, fi, title, out):
    """수식이 살아 있는 엑셀. 첫 장은 기준안 산출표, 오른쪽에 설계안 비교를 둔다."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as L
    wb = Workbook(); ln = Side(style="thin", color="9AA5AF"); BD = Border(ln, ln, ln, ln)
    HD, IN, TT = (PatternFill("solid", fgColor=c) for c in ("E3ECF4", "FFF6D6", "ECF5E4"))

    def put(ws, r, c, v, fmt=None, fill=None, bold=False):
        x = ws.cell(r, c, v); x.border = BD; x.font = Font(name="맑은 고딕", size=10.5, bold=bold, color="14212E")
        x.alignment = Alignment(vertical="center", wrap_text=True, indent=1, horizontal="left" if isinstance(v, str) and not v.startswith("=") else "right")
        if fmt: x.number_format = fmt
        if fill: x.fill = fill
        return x

    def sheet(ws, b):
        e = estimate(b, opt); n = len(e["lines"])
        ws["A1"] = f"{title} 건축비 산출표: {b['name']}"; ws["A1"].font = Font(name="맑은 고딕", size=15, bold=True, color="14212E")
        ws["A2"] = "단위: 만원. 노란 칸의 면적, 단가, 비율, 토목비를 바꾸면 금액이 다시 계산됩니다."; ws["A2"].font = Font(name="맑은 고딕", size=10)
        for c, v in enumerate(["용도", "공사 면적(㎡)", "평", "낮음 단가(만원/평)", "기준 단가(만원/평)", "높음 단가(만원/평)", "근거"], 1): put(ws, 4, c, v, fill=HD, bold=True)
        for i, x in enumerate(e["lines"]):
            r = 5+i; put(ws, r, 1, x["용도"]); put(ws, r, 2, round(x["면적"], 4), "#,##0.0", IN); put(ws, r, 3, f"=B{r}/{PY}", "#,##0.0")
            for k in range(3): put(ws, r, 4+k, x["단가"][k], "#,##0", IN)
            put(ws, r, 7, x["근거"]); ws.row_dimensions[r].height = 46
        a, z = 5, 4+n; q = z+2
        for c, v in enumerate(["비율", "낮음", "기준", "높음"], 1): put(ws, q, c, v, fill=HD, bold=True)
        pr = {}
        for i, (k, v) in enumerate(e["rate"].items()):
            r = q+1+i; pr[k] = r; put(ws, r, 1, k)
            for j in range(3): put(ws, r, 2+j, v[j], "0.00%", IN)
        s = q+len(pr)+2
        for c, v in enumerate(["항목", "낮음", "기준", "높음", "기준안 비중", "근거"], 1): put(ws, s, c, v, fill=HD, bold=True)
        ws.merge_cells(start_row=s, end_row=s, start_column=6, end_column=7)
        rw = {r[0]: s+1+i for i, r in enumerate(e["rows"])}; T = s+1+len(rw)
        for name, val, why in e["rows"]:
            r = rw[name]; put(ws, r, 1, name); put(ws, r, 6, why); put(ws, r, 7, None); ws.merge_cells(start_row=r, end_row=r, start_column=6, end_column=7)
            for j in range(3):
                c, u = L(2+j), L(4+j); w = f"{c}{s+1}+{c}{s+2}"; p = f"{c}{pr[name]}" if name in pr else ""
                f = {"건축공사비": "="+"+".join(f"ROUND(C{i}*{u}{i},0)" for i in range(a, z+1)), "철거·토목·흙막이": val[j],
                     "취득세 등": f"=ROUND(SUM({c}{s+1}:{c}{s+5})*{p},0)", "부가가치세": f"=ROUND(SUM({c}{s+1}:{c}{s+4})*{p},0)"}.get(name, f"=ROUND(({w})*{p},0)")
                put(ws, r, 2+j, f, "#,##0", IN if name.startswith("철거") else None)
            put(ws, r, 5, f"=C{r}/C{T}", "0.0%")
        put(ws, T, 1, "총건축비", fill=TT, bold=True)
        for j in range(3): put(ws, T, 2+j, f"=SUM({L(2+j)}{s+1}:{L(2+j)}{T-1})", "#,##0", TT, True)
        put(ws, T, 5, f"=SUM(E{s+1}:E{T-1})", "0.0%", TT, True); put(ws, T, 6, "토지비, 금융비, 지하층, 가구·인테리어 제외", fill=TT, bold=True); put(ws, T, 7, None, fill=TT); ws.merge_cells(start_row=T, end_row=T, start_column=6, end_column=7)
        put(ws, T+1, 1, "연면적(㎡)"); put(ws, T+1, 2, round(b["gfa"], 4), "#,##0.0"); put(ws, T+2, 1, "평당 총건축비")
        for j in range(3): put(ws, T+2, 2+j, f"={L(2+j)}{T}/(B{T+1}/{PY})", "#,##0")
        for i, t in enumerate(e["notes"]+["사업 초기 예산을 가늠하는 개략 금액입니다. 계약 전에 시공사 두세 곳의 내역 견적으로 확인하십시오."]):
            ws.cell(T+4+i, 1, "• "+t).font = Font(name="맑은 고딕", size=10); ws.merge_cells(start_row=T+4+i, end_row=T+4+i, start_column=1, end_column=7); ws.cell(T+4+i, 1).alignment = Alignment(wrap_text=True, vertical="center"); ws.row_dimensions[T+4+i].height = 32
        for c, w in zip("ABCDEFG", (27, 15, 15, 15, 15, 15, 44)): ws.column_dimensions[c].width = w
        for r in [*range(q, T+3)]: ws.row_dimensions[r].height = 24
        ws.row_dimensions[4].height = 34; page(ws, True)
        return T, s, q

    def page(ws, land):
        ws.page_setup.paperSize = 9; ws.page_setup.orientation = "landscape" if land else "portrait"; ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
        ws.sheet_properties.pageSetUpPr.fitToPage = True; ws.print_options.horizontalCentered = True; ws.sheet_view.showGridLines = False
        for k in ("left", "right", "top", "bottom"): setattr(ws.page_margins, k, .4)
    order = [fi]+[i for i in range(len(blds)) if i != fi]; ref = {}
    for k, i in enumerate(order):
        ws = wb.active if k == 0 else wb.create_sheet(); ws.title = f"{i+1}안"+(" 기준안" if i == fi else ""); ref[i] = (ws.title, *sheet(ws, blds[i]))
    ws = wb[ref[fi][0]]; r0 = ref[fi][3]       # 첫 장의 비율표 오른쪽에 설계안 비교를 둔다
    for c, v in ((5, "총건축비(기준)"), (6, "연면적(㎡)"), (7, "설계안 비교 (단위: 만원)")): put(ws, r0, c, v, fill=HD, bold=True)
    for i in range(min(len(blds), 6)):
        s, T, _, _ = ref[i]; r = r0+1+i
        put(ws, r, 5, f"='{s}'!C{T}", "#,##0"); put(ws, r, 6, f"='{s}'!B{T+1}", "#,##0.0"); put(ws, r, 7, blds[i]["name"]+(" (기준안)" if i == fi else ""))
    wb.save(out)
    return out
