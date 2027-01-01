# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["shapely>=2.0.5", "numpy", "ezdxf>=1.3", "pillow", "openpyxl>=3.1", "mcp>=1.12,<2"]
# ///
"""건축 기획설계 자동화: MCP 서버 + 명령줄 + 입력 화면.
  MCP 서버   uv run studio.py
  한 번에     uv run studio.py run 입력.json [--quality draft|final|none] [--out 폴더]
  입력 화면   uv run studio.py web"""
import datetime, json, os, pathlib, re, shutil, subprocess, sys, threading
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import core, cost, drawings, geo, law, report, scene

HERE = pathlib.Path(__file__).parent
ROOT = lambda: pathlib.Path(os.environ.get("ARCH_OUT") or pathlib.Path.cwd()/"건축기획").resolve()


def folder(name):
    n = re.sub(r'[\\/:*?"<>|\s.]+', "_", name or "").strip("_")[:60]
    if not n:
        raise ValueError("프로젝트 이름이 필요합니다.")
    return ROOT()/n


def load(name):
    p = folder(name)/"project.json"
    if not p.is_file():
        raise ValueError(f"'{name}' 프로젝트가 없습니다. analyze_site를 먼저 실행하십시오.")
    return json.loads(p.read_text("utf-8"))


def save(d):
    f = folder(d["name"]); f.mkdir(parents=True, exist_ok=True)
    (f/"project.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")


# ---------- 1. 대지 ----------
def analyze(project, address="", lat=None, lon=None, polygon=None, site_area=None, width=None, depth=None, zone="", road_side="", road_width=None,
            bcr=None, far=None, uses=None, floors=None, max_height=None, max_floors=None, setback=1.0, tone="", request="", use_map=True):
    notes, src = [], "사용자 입력"
    info, geo_src, poly = {}, None, polygon
    if use_map and lat is None and address:
        g = geo.geocode(address, notes)
        if g:
            lat, lon, geo_src = g
    elif lat is not None:
        geo_src = "사용자가 준 좌표"
    if use_map and lat is not None:
        pp, info = geo.parcel(lat, lon, notes)
        if pp and not poly:
            poly, src = pp, "지적도"
    if poly and src != "지적도" and len(poly) < 3:
        raise ValueError("polygon은 [[동(m), 북(m)], ...] 형식으로 세 점 이상 주십시오.")
    if not poly:
        if not (site_area or (width and depth)):
            raise ValueError("대지 크기를 알 수 없습니다. site_area(㎡) 또는 width·depth(m), polygon 중 하나를 주십시오." + (" 참고: " + " ".join(notes) if notes else ""))
        rs = core.DIRS.get(road_side or "남", (0, -1))
        if not width:
            width = (site_area/1.25)**.5
        depth = site_area/width if site_area else depth
        w, d = (width, depth) if abs(rs[1]) >= .7 else (depth, width)
        poly = [[-w/2, -d/2], [w/2, -d/2], [w/2, d/2], [-w/2, d/2]]
        src = "사각형으로 가정" if not polygon and site_area else "사용자가 준 가로·세로"
        if src == "사각형으로 가정":
            notes.append("대지 모양을 몰라 면적이 같은 사각형으로 가정했습니다. 지적도 경계를 넣으면 배치가 달라질 수 있습니다.")
    z = law.norm_zone(zone) or law.norm_zone(info.get("용도지역"))
    if zone and not law.norm_zone(zone):
        raise ValueError("용도지역 이름을 알 수 없습니다: " + zone + ". 가능한 이름: " + ", ".join(law.DECREE))
    zs = "사용자 입력" if zone else "브이월드 용도지역" if z else "확인 필요"
    if not z and not (bcr and far):
        raise ValueError("용도지역이 필요합니다. 토지이음(eum.go.kr)에서 확인한 이름을 zone에 넣으십시오." + (" 참고: " + " ".join(notes) if notes else ""))
    rsrc = "사용자 입력"
    if not road_side or not road_width:
        rsrc = "가정값"
        notes.append("전면 도로의 " + "와 ".join(x for x, y in (("방향", road_side), ("너비", road_width)) if not y) + "를 몰라 " + ("남쪽" if not road_side else "") + (" 6m" if not road_width else "") + "(으)로 가정했습니다.")
    nb, rd = geo.surroundings(lat, lon, notes) if use_map and lat is not None else ([], [])
    d = {"name": project, "address": address, "date": datetime.date.today().strftime("%Y. %-m. %-d." if os.name != "nt" else "%Y. %#m. %#d."), "lat": lat, "lon": lon, "geo_source": geo_src,
         "polygon": poly, "polygon_source": src, "zone_source": zs, "road_source": rsrc, "price": info.get("공시지가"), "neighbors": nb, "roads": rd, "notes": notes, "request": request,
         "road_side": road_side or "남", "road_width": float(road_width or 6), "specs": []}
    S = core.make_site(poly, d["road_side"], d["road_width"])
    A = S["net"].area
    if site_area and abs(A-site_area) > site_area*.03:
        notes.append(f"도형으로 잰 면적({A:,.1f}㎡)과 입력한 면적({site_area:,.1f}㎡)이 다릅니다. 계산에는 작은 값을 썼습니다.")
        A = min(A, site_area)
    L = dict(zip(("bcr", "far", "basis", "level"), law.limits(z, address, bcr, far)))
    us = [uses] if isinstance(uses, str) else list(uses or ["근린생활시설"])
    d["brief"] = {"site_area": A, "zone": z, "limits": L, "uses": us, "floors": floors, "max_height": max_height, "max_floors": max_floors, "setback": setback, "tone": tone or "모던화이트"}
    f = folder(project); f.mkdir(parents=True, exist_ok=True)
    if use_map and lat is not None:
        half = geo.satellite(lat, lon, f/"위성사진.jpg", notes)
        d["satellite"] = {"path": str(f/"위성사진.jpg"), "half": half} if half else None
    d["notes"] = list(dict.fromkeys(notes))
    save(d)
    return d


def law_view(d):
    B, L, A = d["brief"], d["brief"]["limits"], d["brief"]["site_area"]
    S = core.make_site(d["polygon"], d["road_side"], d["road_width"]); sun = law.sunlight_applies(B["zone"])
    return {"대지면적_㎡": round(A, 1), "대지면적_평": round(A/core.PY, 1), "대지 모양": d["polygon_source"], "용도지역": B["zone"], "건폐율_%": L["bcr"], "용적률_%": L["far"], "근거": L["basis"], "확인 수준": L["level"],
            "최대 건축면적_㎡": round(A*L["bcr"]/100, 1), "최대 연면적_㎡": round(A*L["far"]/100, 1), "도로": f"{d['road_side']}쪽 {d['road_width']:g}m ({d['road_source']})", "도로 후퇴_m": S["back"],
            "정북 일조": "적용" if sun else "해당 없음", "높이별 지을 수 있는 바닥_㎡": {f"{t}m": round(core.envelope(S, t, max(B["setback"], .5), sun).area, 1) for t in (3.6, 10, 13, 16, 20, 30)},
            "주변 건물 수": len(d["neighbors"]), "추가 요청": d["request"], "알림": d["notes"]}


# ---------- 2. 설계안 ----------
def buildings(d):
    S = core.make_site(d["polygon"], d["road_side"], d["road_width"])
    return [core.build(S, d["brief"], s) for s in d["specs"]]


def propose(d, specs=None):
    d["specs"] = specs or core.PRESETS
    B = buildings(d)               # 오류가 있으면 저장하지 않는다
    save(d)
    for p in (folder(d["name"])/"렌더").glob("*.jpg"):
        p.unlink()                 # 이전 설계안의 그림이 섞이지 않게 지운다
    return B


def write_scenes(d, B):
    f = folder(d["name"]); out = []
    for i, b in enumerate(B):
        sc = scene.make(b, d["neighbors"], d["roads"]); out.append(sc)
        (f/f"장면_{i+1}.json").write_text(json.dumps(sc, ensure_ascii=False), "utf-8")
    return out


def model(d, B=None):
    f = folder(d["name"]); SC = write_scenes(d, B or buildings(d))
    t = (HERE/"assets"/"viewer.html").read_text("utf-8")
    j = json.dumps(SC, ensure_ascii=False).replace("<", "\\u003c")
    for k, v in (("__FONT__", report.FONT), ("__TITLE__", report.h(d["name"])), ("__THREE__", (HERE/"assets"/"three.bundle.js").read_text("utf-8").replace("</script", "<\\/script")), ("__SCENES__", j)):
        t = t.replace(k, v)
    (f/"3D모델.html").write_text(t, "utf-8")
    return f/"3D모델.html", SC


def draw(d, i, B=None):
    f = folder(d["name"])/"도면"; f.mkdir(parents=True, exist_ok=True)
    b = (B or buildings(d))[i]; out = []
    for fl in b["floors"]:
        out.append(f/f"{i+1}안_{fl['no']}층_평면도.svg"); out[-1].write_text(drawings.plan(b, fl), "utf-8")
    for x in drawings.FACES:
        out.append(f/f"{i+1}안_{x}.svg"); out[-1].write_text(drawings.elevation(b, x), "utf-8")
    out.append(f/f"{i+1}안_단면도.svg"); out[-1].write_text(drawings.section(b), "utf-8")
    out.append(f/f"{i+1}안_캐드.dxf"); drawings.dxf(b, out[-1])
    return out


# ---------- 3. 렌더 ----------
def render(d, i, views=("street", "aerial"), quality="draft", glb=False, log=None):
    f = folder(d["name"]); sc = f/f"장면_{i+1}.json"
    if not sc.is_file():
        write_scenes(d, buildings(d))
    cmd = ["uv", "run", "--no-project", "--script", str(HERE/"render_bpy.py")] if not os.environ.get("ARCH_RENDER_PYTHON") else [os.environ["ARCH_RENDER_PYTHON"], str(HERE/"render_bpy.py")]
    if cmd[0] == "uv" and not shutil.which("uv"):
        raise RuntimeError("렌더링에는 uv가 필요합니다: https://docs.astral.sh/uv")
    bad = [v for v in views if v not in ("street", "dusk", "aerial", "dusk_aerial")]
    if bad:
        raise ValueError("시점은 street, dusk, aerial, dusk_aerial 중에서 고르십시오: " + ", ".join(bad))
    R = f/"렌더"; names = [f"{i}_{v}_{quality}" for v in views]
    for n in names:
        (R/f"{n}.jpg").unlink(missing_ok=True)
    cmd += [str(sc), str(R)]+[f"{n}={v}:{quality}" for n, v in zip(names, views)]
    if glb:
        cmd += ["--glb", str(f/f"{i+1}안_모델.glb")]
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3000)
    got = [R/f"{n}.jpg" for n in names if (R/f"{n}.jpg").is_file()]
    if len(got) < len(names):
        raise RuntimeError("렌더링 실패: " + (p.stderr or p.stdout)[-600:])
    return got


def make_report(d, final):
    B = buildings(d); SC = [scene.make(b, d["neighbors"], d["roads"]) for b in B]
    f = folder(d["name"])
    return report.build(d, B, SC, final, f/"렌더", f/f"{f.name}_검토서.pdf")


def estimate(d, final, B=None):
    """모든 설계안의 건축비와 수식이 살아 있는 엑셀."""
    B = B or buildings(d); f = folder(d["name"])
    if not 0 <= final < len(B):
        raise ValueError(f"설계안 번호는 1~{len(B)} 중 하나입니다.")
    x = cost.excel(B, d.get("cost"), final, d["name"], f/f"{f.name}_건축비.xlsx")
    return x, [cost.summary(b, d.get("cost")) for b in B]


def claude_specs(d, model_name):
    """Claude Code가 깔려 있으면 선택한 모델에게 설계안을 받는다."""
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("Claude Code(claude 명령)가 설치되어 있지 않습니다.")
    q = ("당신은 건축 기획설계자다. 아래 대지 조건과 법규를 읽고 서로 뚜렷이 다른 설계안 3개를 JSON 배열로만 답하라. 설명 문장과 코드 블록 표시는 쓰지 마라.\n형식 설명:\n" + SPEC_HELP
         + "\n\n조건:\n" + json.dumps({**law_view(d), "용도": d["brief"]["uses"], "희망 층수": d["brief"]["floors"], "톤": d["brief"]["tone"]}, ensure_ascii=False))
    p = subprocess.run([exe, "-p", "--model", model_name, "--output-format", "text", "--tools", ""], input=q, capture_output=True, text=True, encoding="utf-8", timeout=300)
    m = re.search(r"\[.*\]", p.stdout, re.S)
    if p.returncode or not m:
        raise RuntimeError("설계안을 받지 못했습니다: " + (p.stderr or p.stdout)[-200:])
    return json.loads(m.group(0))[:4]


SPEC_HELP = """설계안 하나 = {"name":"A안 이름","concept":"한 문장 설명","ground":"필로티|상가|전체|주거|auto","tone":"모던화이트|벽돌|노출콘크리트|우드내추럴|블랙메탈|커튼월",
 "facade":"세로창|펀치창|가로띠창|커튼월(생략 가능)","num_floors":층수(생략하면 자동),"uses":["1층 용도","2층부터 용도"](생략하면 기본),"floors":[층별 모양, ...]}
층별 모양(1층부터, 모자라면 마지막 것을 반복) = {"w":너비 비율 0.3~1,"d":깊이 비율 0.3~1,"du":좌우 이동 m(-1.5~1.5),"dv":안쪽 이동 m,"notch":[너비 비율,깊이 비율,"오른쪽|왼쪽"] 도로 쪽 모서리 비우기,"h":층고 m,"use":"용도"}
용도: 근린생활시설, 업무시설, 숙박시설, 교육연구시설, 문화집회시설, 의료시설, 창고시설, 공장, 단독주택, 다가구주택, 다세대주택
건폐율, 용적률, 일조, 이격을 넘는 부분은 도구가 자동으로 줄이므로 수치보다 형태와 개념에 집중한다. 층수가 바뀔 수 있으니 concept에는 층 번호나 면적을 적지 않는다."""


def run_all(inp, quality="draft", say=print):
    a = {k: v for k, v in inp.items() if k not in ("specs", "final", "model", "cost") and v not in (None, "")}
    co = cost.options(inp.get("cost"))
    say("1/6 대지와 주변을 조사합니다"); d = analyze(**a); d["cost"] = co
    sp = inp.get("specs")
    if not sp and inp.get("model") not in (None, "", "없음"):
        say("2/6 Claude가 설계안을 구상합니다")
        try:
            sp = claude_specs(d, inp["model"])
        except Exception as e:
            d["notes"].append(f"Claude 설계안을 받지 못해 기본 설계안 3개를 썼습니다. {str(e)[:120]}")
    say("3/6 법규에 맞춰 매스를 만듭니다"); B = propose(d, sp)
    fi = int(inp["final"])-1 if inp.get("final") else None
    if fi is None:      # 저촉·부족이 적고 연면적이 큰 안
        fi = min(range(len(B)), key=lambda i: (sum(c["판정"] in ("부적합", "부족") for c in B[i]["checks"]), -B[i]["gfa"]))
    say("4/6 도면과 3D 모델을 만듭니다"); model(d, B)
    for i in range(len(B)):
        draw(d, i, B)
    if quality != "none":
        for i in range(len(B)):
            say(f"5/6 실사 렌더링: {B[i]['name']}"); render(d, i, ("street", "aerial"), "draft", glb=i == fi)
        render(d, fi, ("street", "dusk", "aerial") if quality == "final" else ("dusk",), quality)
    say("6/6 건축비와 A4 보고서를 만듭니다"); xl, ce = estimate(d, fi, B); pdf, htm = make_report(d, fi)
    say(f"완료: {folder(d['name'])}")
    return {"폴더": str(folder(d["name"])), "보고서": str(pdf or htm), "건축비 엑셀": str(xl), "건축비": ce, "기준안": B[fi]["name"], "설계안": [core.summary(b) for b in B], "알림": d["notes"]}


# ---------- MCP ----------
def serve():
    from mcp.server.fastmcp import FastMCP, Image
    import anyio
    m = FastMCP("arch-design", instructions="주소와 조건으로 대지 분석, 법규 검토, 매스 설계, 도면, 3D 모델, 실사 렌더링, A4 보고서를 만든다. 순서: analyze_site → propose_mass(직접 구상한 설계안을 넣는다) → make_drawings·make_model → render → estimate_cost → make_report. 알림과 '확인 필요' 항목은 사용자에게 그대로 전한다.")
    J = lambda x: json.dumps(x, ensure_ascii=False, indent=1)

    @m.tool()
    async def analyze_site(project: str, address: str = "", lat: float | None = None, lon: float | None = None, polygon: list[list[float]] | None = None, site_area: float | None = None,
                           width: float | None = None, depth: float | None = None, zone: str = "", road_side: str = "", road_width: float | None = None, bcr: float | None = None, far: float | None = None,
                           uses: list[str] | None = None, floors: int | None = None, max_height: float | None = None, max_floors: int | None = None, setback: float = 1.0, tone: str = "", request: str = "") -> str:
        """대지를 조사하고 법정 한도를 계산한다. 프로젝트를 새로 만들거나 덮어쓴다.
        필지 경계와 용도지역은 VWORLD_KEY가 있으면 자동 조회하고, 없으면 zone과 site_area(또는 width·depth, polygon=[[동m,북m]..])를 받아야 한다. 모르는 값은 지어내지 말고 사용자에게 묻는다.
        road_side: 도로가 있는 방위(남, 북동 등). width는 도로에 접한 길이. uses: ["1층 용도","2층부터 용도"]. bcr·far는 조례나 지구단위계획 값이 있을 때만. request: 추가 요청 사항."""
        return J(law_view(await anyio.to_thread.run_sync(lambda: analyze(project, address, lat, lon, polygon, site_area, width, depth, zone, road_side, road_width, bcr, far, uses, floors, max_height, max_floors, setback, tone, request))))

    async def _mass(project: str, designs: list[dict] | None = None) -> str:
        d = load(project)
        return J([core.summary(b) for b in await anyio.to_thread.run_sync(lambda: propose(d, designs))])
    _mass.__doc__ = "설계안을 법규에 맞춰 건물로 만들고 면적·주차·법규 판정을 돌려준다. designs를 비우면 기본 3안을 쓴다. 다시 부르면 이전 설계안과 렌더를 바꾼다.\n" + SPEC_HELP
    m.tool(name="propose_mass")(_mass)

    @m.tool()
    async def make_drawings(project: str, design: int = 1) -> str:
        """설계안 번호(1부터)의 층별 평면도, 입면도, 단면도(SVG)와 캐드 파일(DXF)을 만든다."""
        d = load(project); return J([str(p) for p in await anyio.to_thread.run_sync(lambda: draw(d, design-1))])

    @m.tool()
    async def make_model(project: str) -> str:
        """모든 설계안을 돌려 볼 수 있는 3D 모델 웹 파일(인터넷 없이 열림)을 만든다."""
        d = load(project); return str((await anyio.to_thread.run_sync(lambda: model(d)))[0])

    @m.tool(name="render")
    async def _render(project: str, design: int = 1, views: list[str] = ["street", "aerial"], quality: str = "draft", glb: bool = False) -> list:
        """Blender Cycles 실사 렌더링. views: street(거리), dusk(저녁), aerial(조감), dusk_aerial. quality: draft(비교용) 또는 final(출력용 1600px, 한 장에 2~3분). 첫 실행은 렌더링 엔진(약 400MB)을 내려받는다."""
        if quality not in ("draft", "final"):
            raise ValueError("quality는 draft 또는 final입니다.")
        d = load(project); got = await anyio.to_thread.run_sync(lambda: render(d, design-1, views, quality, glb))
        out = []
        for p in got:
            import io
            from PIL import Image as I
            im = I.open(p); im.thumbnail((960, 600)); b = io.BytesIO(); im.save(b, "JPEG", quality=80)
            out += [str(p), Image(data=b.getvalue(), format="jpeg")]
        return out

    @m.tool()
    async def estimate_cost(project: str, design: int = 1, unit_py: float | None = None, demolition: float | None = None, civil: float | None = None, design_rate: float | None = None,
                            supervision_rate: float | None = None, etc_rate: float | None = None, reserve_rate: float | None = None) -> str:
        """모든 설계안의 건축비를 낮음·기준·높음으로 산정하고 design(기준안 번호)을 첫 장에 둔 엑셀을 만든다. 금액은 만원.
        unit_py: 시공사 견적의 평당 공사비(만원, 부가세 별도). demolition: 철거비. civil: 토목·흙막이 비용. *_rate: 설계·감리·인입 등·예비비 비율(%).
        입력값은 프로젝트에 저장되어 보고서에도 쓰인다. 비운 값은 이전 입력을 지우고 공개 자료 단가나 가정 비율로 돌아간다. 알림은 사용자에게 그대로 전한다."""
        d = load(project); d["cost"] = cost.options(dict(unit_py=unit_py, demolition=demolition, civil=civil, design_rate=design_rate, supervision_rate=supervision_rate, etc_rate=etc_rate, reserve_rate=reserve_rate))
        x, r = await anyio.to_thread.run_sync(lambda: estimate(d, design-1)); save(d)
        return J({"엑셀": str(x), "설계안": r})

    @m.tool(name="make_report")
    async def _report(project: str, final_design: int = 1) -> str:
        """기준안 번호를 정해 A4 검토서(PDF)를 만든다. 이미 만든 렌더를 자동으로 넣는다."""
        d = load(project); pdf, htm = await anyio.to_thread.run_sync(lambda: make_report(d, final_design-1))
        return str(pdf) if pdf else f"크롬이나 엣지를 찾지 못해 HTML만 만들었습니다. 브라우저에서 열어 A4로 인쇄하십시오: {htm}"
    m.run()


# ---------- 입력 화면 ----------
def web(port=8770):
    import http.server, mimetypes, secrets, urllib.parse, webbrowser
    job = {"log": [], "busy": False, "done": None, "err": None}
    token = secrets.token_urlsafe(16)

    def work(inp, q):
        try:
            job["done"] = run_all(inp, q, lambda s: job["log"].append(s))
        except Exception as e:
            job["err"] = str(e)
        job["busy"] = False

    class H(http.server.BaseHTTPRequestHandler):
        def out(self, body, ct="application/json; charset=utf-8", code=200):
            b = body if isinstance(body, bytes) else body.encode()
            self.send_response(code); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

        def okhost(self):
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if not self.okhost():
                return self.out("{}", code=403)
            if u.path == "/":
                return self.out((HERE/"assets"/"form.html").read_text("utf-8").replace("__FONT__", report.FONT).replace("__TOKEN__", token), "text/html; charset=utf-8")
            if u.path == "/state":
                return self.out(json.dumps(job, ensure_ascii=False))
            p = (ROOT()/urllib.parse.unquote(u.path)[7:]).resolve() if u.path.startswith("/files/") else None
            if p and p.is_relative_to(ROOT().resolve()) and p.is_file():
                return self.out(p.read_bytes(), (mimetypes.guess_type(p.name)[0] or "application/octet-stream") + ("; charset=utf-8" if p.suffix in (".html", ".svg") else ""))
            self.out("{}", code=404)

        def do_POST(self):
            if not self.okhost() or self.path != "/run" or self.headers.get("X-Token") != token:
                return self.out("{}", code=403)
            if job["busy"]:
                return self.out('{"error":"이미 만들고 있습니다."}', code=409)
            i = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); q = i.pop("quality", "draft")
            job.update(log=[], busy=True, done=None, err=None)
            threading.Thread(target=work, args=(i, q), daemon=True).start(); self.out("{}")

        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"브라우저에서 여십시오: http://127.0.0.1:{port}  (끝내기: Ctrl+C)", flush=True)
    if not os.environ.get("ARCH_NO_BROWSER"):
        webbrowser.open(f"http://127.0.0.1:{port}")
    s.serve_forever()


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k, v=None: a[a.index(k)+1] if k in a else v
    if not a:
        serve()
    elif a[0] == "web":
        web(int(opt("--port", 8770)))
    elif a[0] == "run":
        if opt("--out"):
            os.environ["ARCH_OUT"] = opt("--out")
        q = opt("--quality", "draft")
        if q not in ("draft", "final", "none"):
            raise SystemExit("--quality는 draft, final, none 중 하나입니다.")
        print(json.dumps(run_all(json.loads(pathlib.Path(a[1]).read_text("utf-8")), q, lambda s: print(s, flush=True)), ensure_ascii=False, indent=1))
    else:
        raise SystemExit(__doc__)
