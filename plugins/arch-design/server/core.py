"""대지 → 법정 외피 → 매스 → 입면까지 계산한다. 좌표는 대지 기준 uv(m): u=도로 방향, v=도로에서 안쪽."""
import math
import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union
import law

PY = 3.305785
DIRS = {"북": (0, 1), "북동": (.707, .707), "동": (1, 0), "남동": (.707, -.707), "남": (0, -1),
        "남서": (-.707, -.707), "서": (-1, 0), "북서": (-.707, .707)}
TONES = {  # 벽, 보조벽, 창틀, 처마(필로티 천장), 입면
    "모던화이트": ("white", "concrete", "dark", "wood", "세로창"),
    "벽돌": ("brick", "concrete", "dark", "wood", "펀치창"),
    "노출콘크리트": ("concrete", "white", "dark", "wood", "가로띠창"),
    "우드내추럴": ("wood", "white", "dark", "wood", "세로창"),
    "블랙메탈": ("black", "concrete", "dark", "wood", "커튼월"),
    "커튼월": ("white", "concrete", "dark", "white", "커튼월")}
PRESETS = [
    {"name": "A안 효율형", "concept": "도로 쪽에 반듯하게 붙여 면적을 가장 많이 확보한 안", "floors": [{}]},
    {"name": "B안 엇갈림형", "concept": "층마다 좌우로 밀어 그림자와 작은 발코니를 만든 안",
     "floors": [{"w": .9, "du": -1}, {"w": .9, "du": 1}]},
    {"name": "C안 테라스형", "concept": "올라갈수록 한쪽 모서리를 비워 층마다 테라스를 둔 안",
     "floors": [{}, {"notch": [.28, .38]}, {"notch": [.36, .5]}, {"notch": [.44, .6]}]}]


def parse_tone(t):
    t = (t or "").replace(" ", "")
    for k, ws in {"벽돌": ("벽돌", "브릭"), "노출콘크리트": ("콘크리트", "노출"), "우드내추럴": ("우드", "목재", "나무", "내추럴", "자연"),
                  "블랙메탈": ("블랙", "검정", "메탈", "금속"), "커튼월": ("커튼월", "유리")}.items():
        if any(w in t for w in ws):
            return k
    return "모던화이트"


# ---------- 대지 ----------
def make_site(polygon, road_side="남", road_width=6.0):
    """polygon: [[동(m), 북(m)], ...]. uv 좌표계 대지와 정북 벡터를 만든다."""
    P = Polygon(polygon)
    if not P.is_valid or P.area < 20:
        raise ValueError("대지 경계가 올바르지 않습니다(꼬였거나 20㎡ 미만).")
    P = shapely.geometry.polygon.orient(P)
    if road_side not in DIRS:
        raise ValueError("road_side는 " + ", ".join(DIRS) + " 중 하나입니다.")
    d = DIRS[road_side]
    pts = list(P.exterior.coords)
    best = max(zip(pts, pts[1:]), key=lambda e: max(0, ((e[1][1]-e[0][1])*d[0] - (e[1][0]-e[0][0])*d[1]) / math.dist(*e))**3 * math.dist(*e))
    (x0, y0), (x1, y1) = best
    th = math.atan2(y1-y0, x1-x0)  # 반시계 방향이므로 안쪽은 왼쪽(+v)
    R = affinity.rotate(affinity.translate(P, -x0, -y0), -th, origin=(0, 0), use_radians=True)
    north = (math.sin(th), math.cos(th))
    back = max(0, (4 - road_width) / 2)  # 4m 미만 도로는 중심선에서 2m 후퇴(건축법 제46조)
    net = R
    if back:
        b = R.bounds
        net = R.intersection(box(b[0]-1, back, b[2]+1, b[3]+1))
    nr = road_width if road_side == "북" else 0
    return {"poly": R, "net": net, "north": north, "theta": th, "origin": (x0, y0), "back": back, "north_road": nr,
            "road_side": road_side, "road_width": road_width}


def to_uv(site, x, y):
    dx, dy, c, s = x-site["origin"][0], y-site["origin"][1], math.cos(site["theta"]), math.sin(site["theta"])
    return dx*c + dy*s, -dx*s + dy*c


def envelope(site, top, setback, sun):
    e = site["net"].buffer(-setback, join_style="mitre")
    if sun:
        d = max(0, law.sunlight_distance(top) - site["north_road"])
        e = e.intersection(affinity.translate(site["net"], -site["north"][0]*d, -site["north"][1]*d))
    if e.geom_type != "Polygon":
        e = max(e.geoms, key=lambda g: g.area) if not e.is_empty else Polygon()
    return e


def max_rect(poly):
    """다각형 안에 들어가는 가장 큰 축 정렬 사각형."""
    if poly.is_empty or poly.area < 1:
        return None
    u0, v0, u1, v1 = poly.bounds
    n = 120
    us, vs = np.linspace(u0, u1, n+1), np.linspace(v0, v1, n+1)
    g = shapely.contains_xy(poly.buffer(1e-6), *np.meshgrid(us, vs))
    cell = g[:-1, :-1] & g[1:, :-1] & g[:-1, 1:] & g[1:, 1:]
    h, best = np.zeros(n, int), (0,)
    for r in range(n):
        h = np.where(cell[r], h+1, 0)
        st = []
        for i in range(n+1):
            cur, s = (h[i] if i < n else 0), i
            while st and st[-1][1] >= cur:
                s, hh = st.pop()
                if hh*(i-s) > best[0]:
                    best = (hh*(i-s), s, i, r+1-hh, r+1)
            st.append((s, cur))
    if best[0] == 0:
        return None
    _, a, b, c, d = best
    return [float(us[a]), float(vs[c]), float(us[b]), float(vs[d])]


# ---------- 매스 ----------
def _r(r):
    return box(*r) if r and r[2]-r[0] > .5 and r[3]-r[1] > .5 else Polygon()


def _clip(a, b):
    return None if not a or not b else [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


def _core(T, ev, center):
    """계단·승강기 코어. 가능한 배치 중 하나를 T 안쪽 뒤편에 놓는다."""
    opts = ([(2.8, 7.4), (7.4, 2.8)] if ev else []) + [(2.8, 5.8), (5.8, 2.8)]
    if T.is_empty:
        return None
    u0, v0, u1, v1 = T.bounds
    for i, (w, d) in enumerate(opts):
        us = ([(u0+u1-w)/2] if center else []) + [u0, u1-w, (u0+u1-w)/2]
        for u in us:
            if u1-u0 < w-.01 or v1-v0 < d-.01:
                continue
            for v in np.arange(v1-d, v0-.01, -.5):
                c = box(u, v, u+w, v+d)
                if T.buffer(.02).contains(c):
                    return {"rect": [float(x) for x in c.bounds], "ev": bool(ev and i < 2)}
    return None


def _assemble(site, spec, base, n, hs, envr, lim, ev):
    fl = spec.get("floors") or [{}]
    W, D = base[2]-base[0], base[3]-base[1]
    polys = []
    for i in range(n):
        f = fl[min(i, len(fl)-1)] if spec.get("name", "")[:2] != "B안" or len(fl) != 2 else fl[i % 2]
        w, d = W*min(max(f.get("w", 1), .3), 1), D*min(max(f.get("d", 1), .3), 1)
        slack_u, slack_v = (W-w)/2, 0
        u = base[0] + slack_u + max(-slack_u-1.5, min(slack_u+1.5, f.get("du", 0)))
        v = base[1] + slack_v + max(-1.5, min(D-d+1.5, f.get("dv", 0)))
        r = _clip([u, v, u+w, v+d], envr[i])
        if not r or r[2]-r[0] < 4 or r[3]-r[1] < 4:
            break
        p = _r(r)
        nt = f.get("notch")
        if nt and i > 0:
            a, b = (r[2]-r[0])*min(nt[0], .6), (r[3]-r[1])*min(nt[1], .6)
            side = nt[2] if len(nt) > 2 else "오른쪽"
            p = p.difference(box(r[0], r[1], r[0]+a, r[1]+b) if "왼" in side else box(r[2]-a, r[1], r[2], r[1]+b))
        polys.append(p)
    return polys


def build(site, brief, spec):
    """spec(설계 제안)을 법정 외피 안으로 잘라 넣어 건물 하나를 만든다."""
    L = brief["limits"]
    A = brief["site_area"]
    max_cov, max_gfa = A*L["bcr"]/100, A*L["far"]/100
    uses = spec.get("uses") or brief["uses"]
    sb = max(brief.get("setback", 1.0), .5)
    sun = law.sunlight_applies(brief["zone"])
    want = spec.get("num_floors") or brief.get("floors")
    nmax = min(want or 30, brief.get("max_floors") or 30)
    pil = spec.get("ground", "auto")
    cap = {"단독주택": 3, "다가구주택": 3, "다세대주택": 4}.get(uses[-1])  # 건축법 시행령 별표 1의 주택 층수
    if cap:
        low = 0 if uses[0] == "단독주택" else max(1, sum(u not in law.HOUSING for u in uses))
        nmax = min(nmax, cap+low)
    rects = {}

    def use(i):
        f = (spec.get("floors") or [{}])
        u = f[i].get("use") if i < len(f) else None
        u = u or uses[min(i, len(uses)-1)]
        return u if u in law.USES else next((k for k in law.USES if u[:2] in k), "근린생활시설")

    def heights(n):
        out, z = [], 0.0
        f = spec.get("floors") or [{}]
        for i in range(n):
            h = (f[i].get("h") if i < len(f) else None) or law.USES[use(i)][0]
            if i == 0 and use(0) in law.HOUSING and ground != "주거":
                h = 3.0
            h = min(max(h, 2.6), 15)
            out.append((z, h)); z += h
        return out

    def rect_at(top):
        k = round(top, 2)
        if k not in rects:
            rects[k] = max_rect(envelope(site, top, sb, sun))
        return rects[k]

    def attempt(n, scale):
        hs = heights(n)
        if brief.get("max_height") and hs[-1][0]+hs[-1][1] > brief["max_height"]+.001:
            return None
        envr = [rect_at(z+h) for z, h in hs]
        b0 = envr[0]
        if not b0:
            return None
        W, D = b0[2]-b0[0], b0[3]-b0[1]
        sw = scale**.5 if min(W, D)*scale**.5 > 6 else 1
        sd = scale/sw
        cu = (b0[0]+b0[2])/2
        base = [cu-W*sw/2, b0[1], cu+W*sw/2, b0[1]+D*sd]
        if pil_on:
            base[1] = b0[1]
        polys = _assemble(site, spec, base, n, hs, envr, L, None)
        if len(polys) < n:
            return None
        T = polys[0]
        for p in polys[1:]:
            T = T.intersection(p)
        if T.geom_type != "Polygon":
            T = max(T.geoms, key=lambda g: g.area, default=Polygon())
        home = use(n-1) in law.HOUSING
        core = _core(T, n >= 4 or (n >= 3 and not home), home and T.area > 90)
        if not core:
            return None
        cb = box(*core["rect"])
        enc = polys[0]
        if pil_on:
            enc = cb
            if ground == "상가":
                back = polys[0].intersection(box(-999, polys[0].bounds[1]+5.6, 999, 999))
                u = unary_union([cb, back])
                if back.area > 25 and u.geom_type == "Polygon":
                    enc = u
        areas = [enc.area] + [p.area for p in polys[1:]]
        cov = unary_union(polys).area
        return {"n": n, "hs": hs, "polys": polys, "core": core, "enc": enc, "areas": areas, "cov": cov, "gfa": sum(areas),
                "home": sum(a for i, a in enumerate(areas) if use(i) in law.HOUSING[1:]), "scale": scale}

    def best_for(n):
        ok = lambda r: r and r["cov"] <= max_cov+.01 and r["gfa"] <= max_gfa+.01 and r["home"] <= 660  # 다가구·다세대 주택 면적 한도
        r = attempt(n, 1.0)
        if ok(r):
            return r
        lo, hi, got = .1, 1.0, None
        for _ in range(16):
            m = (lo+hi)/2
            r = attempt(n, m)
            if r is None:       # 너무 작아 코어가 안 들어감
                lo = m
            elif ok(r):
                got, lo = r, m
            else:
                hi = m
        return got

    res = None
    modes = {"필로티": ["필로티"], "상가": ["상가"], "전체": ["전체"], "주거": ["주거"]}.get(pil)
    if not modes:
        modes = ["주거"] if use(0) == "단독주택" else ["필로티"] if use(0) in law.HOUSING or A < 180 else ["상가"] if A < 700 else ["전체"]
    ground = modes[0]
    pil_on = ground in ("필로티", "상가")
    cands = [best_for(n) for n in ([nmax] if want else range(1, nmax+1))]
    cands = [c for c in cands if c]
    if not cands and want:
        cands = [c for c in (best_for(n) for n in range(nmax-1, 0, -1)) if c][:1]
    if not cands:
        raise ValueError("이 대지에는 계단실을 갖춘 건물이 들어가지 않습니다. 대지 크기, 이격거리, 층수를 확인하십시오.")
    top = max(c["gfa"] for c in cands)
    res = next(c for c in cands if c["gfa"] >= top*.97)
    b = {"name": spec.get("name", "설계안"), "concept": spec.get("concept", ""), "tone": spec.get("tone") or brief["tone"],
         "facade": spec.get("facade"), "ground": ground, "core": res["core"], "site": site, "brief": brief,
         "wanted": want, "floors": []}
    for i, ((z, h), p) in enumerate(zip(res["hs"], res["polys"])):
        b["floors"].append({"no": i+1, "z": z, "h": h, "use": use(i) if not (i == 0 and ground == "필로티") else "필로티 주차장",
                            "poly": p, "enc": res["enc"] if i == 0 else p, "area": res["areas"][i]})
    b["cov"], b["gfa"], b["height"] = res["cov"], res["gfa"], sum(res["hs"][-1])
    _units(b); _parking(b); b["checks"] = check(b)
    return b


def _units(b):
    """층별 평면: 주거는 세대, 그 외는 열린 공간으로 나눈다."""
    cb = box(*b["core"]["rect"])
    total = 0
    for f in b["floors"]:
        rest = f["enc"].difference(cb.buffer(.01, join_style="mitre"))
        f["rooms"] = []
        if rest.area < 8:
            continue
        if f["use"] not in law.HOUSING or f["use"] == "단독주택":
            parts = [rest] if rest.geom_type == "Polygon" else [g for g in rest.geoms if g.area > 3]
            if f["use"] == "단독주택":
                f["rooms"] = _dwelling(max(parts, key=lambda g: g.area), "")
                total += f["no"] == 1
            else:
                main = max(parts, key=lambda g: g.area)
                u0, v0, u1, v1 = b["core"]["rect"]
                wc = None
                for cand in ((u1, v1-2.2, u1+2.6, v1), (u0-2.6, v1-2.2, u0, v1), (u0, v0-2.2, u0+2.6, v0)):
                    if main.buffer(.05).contains(box(*cand)) and f["area"] > 45:
                        wc = box(*cand); break
                if wc:
                    f["rooms"].append({"name": "화장실", "poly": wc}); main = main.difference(wc)
                    main = main if main.geom_type == "Polygon" else max(main.geoms, key=lambda g: g.area)
                nm = {"근린생활시설": "상가", "업무시설": "사무실", "숙박시설": "객실부", "창고시설": "창고", "공장": "작업장"}.get(f["use"], f["use"])
                f["rooms"].insert(0, {"name": nm, "poly": main})
            continue
        # 공동주택·다가구: 코어 중심선 좌우로 나눈 뒤, 넓으면 2세대씩
        n = max(1, min(2, round(rest.area/55)))
        c = (b["core"]["rect"][0]+b["core"]["rect"][2])/2
        u0, v0, u1, v1 = rest.bounds
        halves = [rest]
        if n == 2 and c-u0 > 3.4 and u1-c > 3.4:
            halves = [rest.intersection(box(u0, v0, c, v1)), rest.intersection(box(c, v0, u1, v1))]
        for k, hpoly in enumerate(halves):
            g = hpoly if hpoly.geom_type == "Polygon" else max(hpoly.geoms, key=lambda x: x.area)
            total += 1
            f["rooms"] += _dwelling(g, f"{f['no']}0{k+1}호 ")
    b["households"] = total


def _dwelling(g, tag):
    """세대 안을 거실·주방, 침실, 욕실로 나누는 개략 배치."""
    u0, v0, u1, v1 = g.bounds
    W, D = u1-u0, v1-v0
    if g.area < 24:
        return [{"name": tag+"원룸", "poly": g}]
    cut = v0 + max(3.2, D*.5)
    out, back = [], g.intersection(box(u0, cut, u1, v1))
    front = g.intersection(box(u0, v0, u1, cut))
    big = lambda x: x if x.geom_type == "Polygon" else max(getattr(x, "geoms", [Polygon()]), key=lambda q: q.area, default=Polygon())
    r = max_rect(big(back))
    if not r or (r[2]-r[0])*(r[3]-r[1]) < 9:
        return [{"name": tag+"거실·주방", "poly": g}]
    zone = back.intersection(box(r[0], cut, r[2], v1))         # 침실·욕실 구역, 나머지는 거실에 붙인다
    a0, c0, a1, c1 = zone.bounds
    nbed = 1 if a1-a0 < 6.4 else 2 if a1-a0 < 10 else 3
    left = zone.intersection(box(a0, c0, a0+1.8, c1))
    if c1-c0 > 4:
        out += [{"name": "욕실", "poly": left.intersection(box(a0, c0, a0+1.8, c0+2.5))}, {"name": "수납", "poly": left.intersection(box(a0, c0+2.5, a0+1.8, c1))}]
    else:
        out.append({"name": "욕실", "poly": left})
    step = (a1-a0-1.8)/nbed
    out += [{"name": "침실", "poly": big(zone.intersection(box(a0+1.8+step*i, c0, a0+1.8+step*(i+1), c1)))} for i in range(nbed)]
    out.insert(0, {"name": tag+"거실·주방", "poly": big(unary_union([front, back.difference(zone)]).buffer(0))})
    return [q for q in out if q["poly"].geom_type == "Polygon" and q["poly"].area > 1]


def _parking(b):
    areas = {}
    for f in b["floors"]:
        if f["use"] != "필로티 주차장":
            areas[f["use"]] = areas.get(f["use"], 0)+f["area"]
    need = law.parking(areas, b["households"])
    site = b["site"]["net"].buffer(-.2, join_style="mitre")
    u0, v0, u1, v1 = site.bounds
    c = b["core"]["rect"]
    cols = []
    p0 = b["floors"][1]["poly"] if len(b["floors"]) > 1 else b["floors"][0]["poly"]
    if b["ground"] in ("필로티", "상가"):
        a0, c0, a1, c1 = b["floors"][0]["poly"].bounds
        k = max(1, math.ceil((a1-a0-.5)/8.2))
        for i in range(k+1):
            for v in (c0+.1, max(c0+5.3, c1-.6)):
                q = box(a0+.1+(a1-a0-.7)*i/k, v, a0+.6+(a1-a0-.7)*i/k, v+.5)
                if b["floors"][0]["poly"].contains(q) and not q.intersects(b["floors"][0]["enc"]) and p0.buffer(1.6).contains(q):
                    cols.append(q)
    walk = box(c[0], -1, c[0]+1.2, c[1])
    block = unary_union([b["floors"][0]["enc"].buffer(.1)] + cols + [walk])
    stalls = []

    def row(v, limit):
        u = u0
        while u+2.5 <= u1+.01 and len(stalls) < limit:
            s = box(u, v, u+2.5, v+5)
            if site.buffer(.02).contains(s) and not s.intersects(block):
                stalls.append(s); u += 2.5
            else:
                u += .1
    if need <= 8:      # 도로에서 바로 대는 소규모 주차(연접은 5대 이하일 때만)
        row(v0+.02, need)
        if len(stalls) < need <= 5:
            row(v0+5.1, need)
    else:              # 차로 6m를 둔 일반 배치, 차량 출입구 폭 6m 비움
        block = unary_union([block, box(u1-6, v0-1, u1, v0+6)])
        v = v0+.02
        while v+5 <= v1 and len(stalls) < need:
            row(v, need); row(v+11, need); v += 16
    b["stalls"], b["cols"], b["walk"], b["park_need"] = stalls, cols, walk.intersection(b["site"]["poly"]), need


def check(b):
    """완성된 형상을 다시 재어 법규와 대조한다(생성 과정과 독립)."""
    S, B, L = b["site"], b["brief"], b["brief"]["limits"]
    A = B["site_area"]
    out = []
    add = lambda name, rule, val, ok, note="": out.append({"항목": name, "기준": rule, "계획": val, "판정": ok, "비고": note})
    cov = unary_union([f["poly"] for f in b["floors"]]).area
    gfa = sum(f["enc"].area for f in b["floors"])
    lv = "적합" if L["level"] != "재확인" else "조례 확인"
    add("건폐율", f"{L['bcr']:g}% 이하", f"{cov/A*100:.1f}%", lv if cov/A*100 <= L["bcr"]+.05 else "부적합", L["basis"])
    add("용적률", f"{L['far']:g}% 이하", f"{gfa/A*100:.1f}%", lv if gfa/A*100 <= L["far"]+.05 else "부적합", "필로티 주차 면적 제외")
    if B.get("max_height"):
        add("높이", f"{B['max_height']:g}m 이하", f"{b['height']:.1f}m", "적합" if b["height"] <= B["max_height"]+.01 else "부적합", "사용자 입력값")
    if law.sunlight_applies(B["zone"]):
        bad = []
        for f in b["floors"]:
            d = max(0, law.sunlight_distance(f["z"]+f["h"]) - S["north_road"])
            moved = affinity.translate(f["poly"], S["north"][0]*d, S["north"][1]*d)
            if moved.difference(S["net"].buffer(.03)).area > .05:
                bad.append(f"{f['no']}층")
        add("정북 일조", "10m 이하 1.5m, 초과분은 높이의 1/2", "모든 층 충족" if not bad else ", ".join(bad)+" 저촉", "적합" if not bad else "부적합", "건축법 시행령 제86조")
    else:
        add("정북 일조", "전용·일반주거지역에만 적용", "해당 없음", "해당 없음", B["zone"])
    g = min(S["net"].exterior.distance(f["poly"]) for f in b["floors"])
    add("경계선 이격", f"{max(B.get('setback', 1), .5):g}m 이상", f"최소 {g:.2f}m", "적합" if g >= max(B.get("setback", 1), .5)-.02 else "부적합", "민법 0.5m, 대지 안의 공지는 조례")
    w = S["road_width"]
    add("도로", "너비 4m 이상, 2m 이상 접함" if gfa < 2000 else "너비 6m 이상, 4m 이상 접함", f"너비 {w:g}m" + (f", {S['back']:.1f}m 후퇴" if S["back"] else ""),
        "적합" if w >= (6 if gfa >= 2000 else 4) else "확인 필요", "건축법 제44조, 시행령 제28조")
    n, have = b["park_need"], len(b["stalls"])
    add("주차", f"{n}대 이상", f"{have}대", "적합" if have >= n else "부족", "국가 기준. 조례가 더 강할 수 있음" if have >= n else f"{n-have}대 부족: 지하·기계식 주차 또는 용도 조정 검토")
    add("승강기", "6층 이상이며 연면적 2,000㎡ 이상이면 의무", "설치" if b["core"]["ev"] else "없음",
        "적합" if b["core"]["ev"] or not (len(b["floors"]) >= 6 and gfa >= 2000) else "부적합", "건축법 제64조")
    add("직통계단", "용도·층별 면적에 따라 2개소", "1개소", "확인 필요" if max(f["area"] for f in b["floors"][1:] or b["floors"]) > 200 else "적합", "건축법 시행령 제34조")
    add("조경", "대지 200㎡ 이상이면 조례 비율", "대상" if A >= 200 else "비대상", "확인 필요" if A >= 200 else "해당 없음", "건축법 제42조")
    home = [f for f in b["floors"] if f["use"] in law.HOUSING]
    if home:
        u, ha = home[-1]["use"], sum(f["area"] for f in home)
        lim = {"단독주택": 3, "다가구주택": 3, "다세대주택": 4}[u]
        ok = len(home) <= lim and (u == "단독주택" or ha <= 660)
        add("주택 층수·면적", f"{u} {lim}개 층 이하" + ("" if u == "단독주택" else ", 660㎡ 이하"), f"{len(home)}개 층, {ha:,.0f}㎡", "적합" if ok else "부적합", "건축법 시행령 별표 1")
    if b["floors"][-1]["use"] == "다세대주택":
        add("채광 이격", "창이 있는 벽면 기준 이격", "미검토", "확인 필요", "건축법 시행령 제86조 제3항")
    return out


# ---------- 입면과 3D 부재 ----------
def edges(poly):
    p = shapely.geometry.polygon.orient(poly)
    c = list(p.exterior.coords)
    return [(a, q) for a, q in zip(c, c[1:]) if math.dist(a, q) > .05]


def windows(b, f, a, q):
    """벽 한 면의 창: (시작, 끝, 아래, 위) 목록. 면 길이를 따라 잰다."""
    Ln = math.dist(a, q)
    pat = b["facade"] or TONES[parse_tone(b["tone"])][4]
    z, h = f["z"], f["h"]
    nv = -(q[0]-a[0])/Ln  # 바깥쪽 법선의 v성분
    shop = f["no"] == 1 and b["ground"] != "필로티" and f["use"] in ("근린생활시설", "업무시설", "문화집회시설")
    if b["ground"] == "필로티" and f["no"] == 1:
        return [(Ln/2-.6, Ln/2+.6, 0.02, 2.3)] if nv < -.5 and Ln > 2 else []
    if Ln < 1.6:
        return []
    if f["use"] in ("창고시설", "공장"):
        return [(Ln*i/4+.8, Ln*(i+1)/4-.8, z+h-1.8, z+h-.8) for i in range(4)] if Ln > 12 else []
    mid = ((a[0]+q[0])/2, (a[1]+q[1])/2)
    if nv > .5 or (abs(nv) < .5 and not shop):  # 옆·뒤는 작게
        k = max(1, int(Ln//3.4))
        s = Ln/k
        ww = min(1.5, s*.5)
        cr = box(*b["core"]["rect"]).buffer(.4)
        out = []
        for i in range(k):
            m = s*(i+.5); t = m/Ln
            pt = shapely.Point(a[0]+(q[0]-a[0])*t, a[1]+(q[1]-a[1])*t)
            out.append((m-.35, m+.35, z+1.0, z+h-.9) if cr.contains(pt) else (m-ww/2, m+ww/2, z+.9, z+h-.6))
        return out
    if shop:
        return [(.35, Ln-.35, z+.05, z+h-.7)]
    if pat == "커튼월":
        return [(.25, Ln-.25, z+.15, z+h-.35)]
    if pat == "가로띠창":
        return [(.6, Ln-.6, z+.8, z+h-.75)]
    if pat == "펀치창":
        k = max(1, round(Ln/2.9)); s = Ln/k
        return [(s*(i+.5)-min(.85, s*.3), s*(i+.5)+min(.85, s*.3), z+.45, z+h-.65) for i in range(k)]
    k = max(2, round(Ln/1.5)); s = (Ln-.6)/k  # 세로창: 넓고 좁은 창을 층마다 엇갈리게
    return [(.3+s*i+.14, .3+s*(i+1)-(.14 if (i+f["no"]) % 3 else .55), z+.1, z+h-.45) for i in range(k)]


def solids(b):
    """3D 부재 목록: {p:[[u,v]..], z0, z1, m}. 뷰어, 렌더, 입면이 함께 쓴다."""
    wall, sub, frame, soffit, _ = TONES[parse_tone(b["tone"])]
    out = []
    add = lambda poly, z0, z1, m: [out.append({"p": [[round(x, 3), round(y, 3)] for x, y in g.exterior.coords[:-1]],
        "h": [[[round(x, 3), round(y, 3)] for x, y in r.coords[:-1]] for r in g.interiors], "z0": round(z0, 3), "z1": round(z1, 3), "m": m})
        for g in (getattr(poly, "geoms", [poly]) if not poly.is_empty else []) if g.geom_type == "Polygon" and g.area > .002 and z1-z0 > .004]
    F = b["floors"]
    for i, f in enumerate(F):
        z, h, p = f["z"], f["h"], f["enc"]
        inner = p.buffer(-.22, join_style="mitre")
        add(inner, z, z+.12, "floor")
        add(inner, z+h-.32, z+h-.02, "ceiling")
        add(box(*b["core"]["rect"]).buffer(-.25), z+.12, z+h-.32, "concrete")
        for r in f["rooms"]:       # 실내 조명
            g = r["poly"].buffer(-.5)
            if g.is_empty:
                continue
            x0, y0, x1, y1 = g.bounds
            nu, nv = max(1, round((x1-x0)/3.2)), max(1, round((y1-y0)/3.2))
            for c in (shapely.Point(x0+(x1-x0)*(j+.5)/nu, y0+(y1-y0)*(k+.5)/nv) for j in range(nu) for k in range(nv)):
                if g.contains(c):
                    add(box(c.x-.6, c.y-.08, c.x+.6, c.y+.08), z+h-.37, z+h-.33, "lamp")
        m = sub if (i == 0 and b["ground"] != "주거") else wall
        E0 = edges(p); P0 = [e[0] for e in E0]
        for a, q in E0:
            Ln = math.dist(a, q); d = ((q[0]-a[0])/Ln, (q[1]-a[1])/Ln); nin = (-d[1], d[0])
            def strip(s, e, t0=0., t1=.25):
                P = lambda s, t: (a[0]+d[0]*s+nin[0]*t, a[1]+d[1]*s+nin[1]*t)
                return Polygon([P(s, t0), P(e, t0), P(e, t1), P(s, t1)])
            ws = windows(b, f, a, q)
            w0 = P0[P0.index(a)-1]                 # 볼록 모서리는 앞 벽이 이미 채우므로 겹치지 않게 비운다
            x = .25 if (a[0]-w0[0])*(q[1]-a[1])-(a[1]-w0[1])*(q[0]-a[0]) > 0 else 0
            for s, e, lo, hi in ws:
                add(strip(x, s), z, z+h, m)
                add(strip(s, e), z, lo, m); add(strip(s, e), hi, z+h, m)
                add(strip(s, e, .13, .15), lo, hi, "glass")
                for k0, k1 in ((lo, lo+.05), (hi-.05, hi)):
                    add(strip(s, e, .1, .18), k0, k1, frame)
                k = max(1, round((e-s)/1.3))
                for j in range(k+1):
                    c = s+.025+(e-s-.05)*j/k
                    add(strip(c-.025, c+.025, .09, .19), lo, hi, frame)
                x = e
            add(strip(x, Ln), z, z+h, m)
        above = F[i+1]["poly"] if i+1 < len(F) else Polygon()
        full = f["poly"]
        if i == 0 and i+1 < len(F):
            over = F[1]["poly"].difference(p)      # 필로티 천장
            add(over, F[1]["z"]-.06, F[1]["z"]+.02, soffit)
            add(over.intersection(F[1]["poly"].buffer(-.02, join_style="mitre")), F[1]["z"]+.02, F[1]["z"]+.1, "concrete")
            for g in getattr(over, "geoms", [over]):
                for v in np.arange(g.bounds[1]+1.5, g.bounds[3]-.5, 3) if not g.is_empty else []:
                    for u in np.arange(g.bounds[0]+1.5, g.bounds[2]-.5, 3):
                        if g.contains(shapely.Point(u, v)):
                            add(shapely.Point(u, v).buffer(.09), F[1]["z"]-.075, F[1]["z"]-.061, "lamp")
            full = p
        elif i+1 < len(F):
            over = above.difference(full)
            add(over, F[i+1]["z"]-.05, F[i+1]["z"]+.02, soffit)
        deck = full.difference(above)
        if deck.area > .3:
            top = z+h
            last = i+1 == len(F)
            add(deck, top-.02, top+.06, "roof" if last else "deck")
            rim = full.buffer(.001).difference(full.buffer(-.18, join_style="mitre")).intersection(deck)
            add(rim, top+.06, top+(.35 if last else .16), m)
            if not last:
                out_line = full.buffer(-.09, join_style="mitre").exterior.intersection(deck.buffer(-.02))
                if not out_line.is_empty:
                    add(out_line.buffer(.012, cap_style="flat"), top+.16, top+1.2, "rail")
                    add(out_line.buffer(.03, cap_style="flat"), top+1.2, top+1.25, frame)
    for c in b["cols"]:
        add(c, 0, F[0]["h"], sub)
    return out


def summary(b):
    B = b["brief"]
    return {"안": b["name"], "개념": b["concept"], "디자인 톤": parse_tone(b["tone"]), "1층": b["ground"], "층수": len(b["floors"]), "높이_m": round(b["height"], 1),
            "건축면적_㎡": round(b["cov"], 1), "연면적_㎡": round(b["gfa"], 1), "건폐율_%": round(b["cov"]/B["site_area"]*100, 1),
            "용적률_%": round(b["gfa"]/B["site_area"]*100, 1), "세대수": b["households"], "주차_계획": len(b["stalls"]), "주차_법정": b["park_need"],
            "층별": [{"층": f["no"], "용도": f["use"], "면적_㎡": round(f["area"], 1), "층고_m": f["h"]} for f in b["floors"]],
            "안내": (["다가구·다세대주택은 주택 면적 660㎡까지만 지을 수 있어 규모를 줄였습니다. 더 크게 지으려면 연립주택이나 아파트 기준으로 검토해야 합니다."] if 600 < sum(f["area"] for f in b["floors"] if f["use"] in law.HOUSING[1:]) else [])+([f"요청하신 {b['wanted']}층은 법정 한도 안에 들어가지 않아 {len(b['floors'])}층으로 줄였습니다."] if b["wanted"] and b["wanted"] > len(b["floors"]) else []),
            "법규": b["checks"]}
