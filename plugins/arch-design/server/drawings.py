"""평면·입면·단면·배치도를 SVG로, 평면·입면 전체를 DXF(캐드)로 그린다."""
import html, math
from shapely import affinity
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polylabel, unary_union
import core, law

INK, BLUE, RED, GREEN = "#14212e", "#1f4e79", "#b3321f", "#4c7a34"
TEXT = "font-family:Hahmlet,'Noto Serif CJK KR',serif;font-weight:500"


class Svg:
    """실제 길이(m)를 그대로 쓰는 캔버스. 글자와 선은 k(그림 1mm에 해당하는 m)로 크기를 맞춘다."""
    def __init__(s, x0, y0, x1, y1, wmm=180, hmm=120):
        s.k = max((x1-x0)/wmm, (y1-y0)/hmm)
        cx, cy, W, H = (x0+x1)/2, (y0+y1)/2, wmm*s.k, hmm*s.k
        s.x0, s.y1, s.W, s.H, s.o, s.wmm, s.hmm = cx-W/2, cy+H/2, W, H, [], wmm, hmm

    def P(s, x, y):
        return f"{x-s.x0:.3f},{s.y1-y:.3f}"

    def poly(s, g, fill="none", line=INK, w=.25, dash=None, op=1):
        for p in getattr(g, "geoms", [g]):
            if p.is_empty or p.geom_type != "Polygon":
                continue
            d = " ".join("M" + " L".join(s.P(x, y) for x, y in r.coords) + "Z" for r in [p.exterior, *p.interiors])
            s.o.append(f'<path d="{d}" fill="{fill}" fill-rule="evenodd" fill-opacity="{op}" stroke="{line}" stroke-width="{w*s.k:.4f}"' + (f' stroke-dasharray="{" ".join(f"{x*s.k:.3f}" for x in dash)}"' if dash else "") + '/>')

    def line(s, pts, line=INK, w=.25, dash=None):
        s.o.append(f'<polyline points="{" ".join(s.P(*p) for p in pts)}" fill="none" stroke="{line}" stroke-width="{w*s.k:.4f}"' + (f' stroke-dasharray="{" ".join(f"{x*s.k:.3f}" for x in dash)}"' if dash else "") + '/>')

    def text(s, x, y, t, mm=3, anchor="middle", color=INK, bold=False, rot=0, halo=True):
        X, Y = x-s.x0, s.y1-y
        s.o.append(f'<text x="{X:.3f}" y="{Y:.3f}" dy="{.35*mm*s.k:.3f}" font-size="{mm*s.k:.4f}" text-anchor="{anchor}" fill="{color}" style="{TEXT}{";font-weight:800" if bold else ""}"'
                   + (f' transform="rotate({-rot} {X:.3f} {Y:.3f})"' if rot else "") + (f' stroke="#fff" stroke-width="{.7*s.k:.3f}" paint-order="stroke" stroke-linejoin="round"' if halo else "") + f'>{html.escape(t)}</text>')

    def dim(s, a, b, off, t=None):
        """a→b 치수선. off는 왼쪽(+)으로 띄우는 거리(mm)."""
        L = math.dist(a, b)
        if L < .05:
            return
        d = ((b[0]-a[0])/L, (b[1]-a[1])/L); n = (-d[1]*off*s.k, d[0]*off*s.k)
        p, q = (a[0]+n[0], a[1]+n[1]), (b[0]+n[0], b[1]+n[1])
        s.line([p, q], w=.15)
        for e, f in ((p, a), (q, b)):
            s.line([(f[0]+n[0]*.25, f[1]+n[1]*.25), (e[0]+n[0]*.15, e[1]+n[1]*.15)], w=.1)
            s.line([(e[0]-.9*s.k*(d[0]+d[1]), e[1]-.9*s.k*(d[1]-d[0])), (e[0]+.9*s.k*(d[0]+d[1]), e[1]+.9*s.k*(d[1]-d[0]))], w=.35)
        r = math.degrees(math.atan2(d[1], d[0])); r = r-180 if r > 91 else r+180 if r < -89 else r
        g = 2.0*s.k*(1 if off > 0 else -1)
        s.text((p[0]+q[0])/2-d[1]*g, (p[1]+q[1])/2+d[0]*g, t or f"{L*1000:,.0f}", 2.5, rot=r)

    def north(s, n, mmx=None, mmy=12):
        x, y = s.x0+(mmx or s.wmm-10)*s.k, s.y1-mmy*s.k
        r = 6*s.k; p = (-n[1], n[0])
        s.poly(Polygon([(x+n[0]*r, y+n[1]*r), (x-n[0]*r*.6+p[0]*r*.5, y-n[1]*r*.6+p[1]*r*.5), (x-n[0]*r*.25, y-n[1]*r*.25), (x-n[0]*r*.6-p[0]*r*.5, y-n[1]*r*.6-p[1]*r*.5)]), INK)
        s.text(x+n[0]*r*1.45, y+n[1]*r*1.45, "북", 3, bold=True)

    def scale(s):
        L = next(x for x in (1, 2, 5, 10, 20, 50, 100) if x/s.k > 18)
        x, y = s.x0+4*s.k, s.y1-s.H+3*s.k
        for i in range(2):
            s.poly(box(x+L/2*i, y, x+L/2*(i+1), y+1.2*s.k), INK if i == 0 else "#fff", w=.2)
        s.text(x+L+1.5*s.k, y+.6*s.k, f"{L}m", 2.7, "start")

    def svg(s):
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.W:.3f} {s.H:.3f}" width="{s.wmm}mm" height="{s.hmm}mm">' + "".join(s.o) + "</svg>"


def _core(s, b, f, top):
    u0, v0, u1, v1 = b["core"]["rect"]
    s.poly(box(u0, v0, u1, v1).buffer(0).difference(box(u0+.2, v0+.2, u1-.2, v1-.2)), INK, w=.1)
    tall = v1-v0 > u1-u0
    L = (v1-v0 if tall else u1-u0)
    ev = 2.3 if b["core"]["ev"] else 0
    at = (lambda a, c, d, e: box(u0+c, v1-e, u1-c if d is None else u0+d, v1-a)) if tall else (lambda a, c, d, e: box(u0+a, v0+c, u0+e, v1-c if d is None else v0+d))
    st = 4.1
    s.poly(at(.2, .2, None, st), "#f3f5f7", w=.15)
    n = 11
    for i in range(1, n+1):
        x = 1.2+(st-1.25)*i/n
        s.line([(u0+.2, v1-x), (u1-.2, v1-x)] if tall else [(u0+x, v0+.2), (u0+x, v1-.2)], w=.12)
    mid = (u0+u1)/2 if tall else (v0+v1)/2
    s.line([(mid, v1-st), (mid, v1-1.2)] if tall else [(u0+1.2, mid), (u0+st, mid)], w=.3)
    cu, cv = ((u0+u1)/2, v1-.72) if tall else (u0+.72, (v0+v1)/2)
    s.text(cu, cv, "계단", 2.3)
    if ev:
        g = at(L-ev, .35, None, L-.25); s.poly(g, "#fff", w=.3)
        a, c, d, e = g.bounds
        s.line([(a, c), (d, e)], w=.12); s.line([(a, e), (d, c)], w=.12); s.text((a+d)/2, (c+e)/2, "EV", 2.6, bold=True)
    # 출입문: 도로 쪽이 열려 있으면 앞으로, 아니면 옆으로
    hall = (at(st, .2, None, L-ev-.1)).bounds
    c = ((hall[0]+hall[2])/2, (hall[1]+hall[3])/2)
    sides = [((u1-.12, c[1]), (1, 0)), ((u0+.12, c[1]), (-1, 0)), ((c[0], v0+.12), (0, -1)), ((c[0], v1-.12), (0, 1))]
    for (x, y), (dx, dy) in sides:
        room = next((r for r in f["rooms"] if r["poly"].distance(__import__("shapely").Point(x+dx*.5, y+dy*.5)) < .05), None)
        if room or (f["no"] == 1 and dy == -1):
            _door(s, x, y, dx, dy); break


def _door(s, x, y, dx, dy, w=.9):
    t = (-dy, dx)
    s.poly(LineString([(x-t[0]*w/2, y-t[1]*w/2), (x+t[0]*w/2, y+t[1]*w/2)]).buffer(.14, cap_style="flat"), "#fff", "#fff", .1)
    h = (x-t[0]*w/2, y-t[1]*w/2)
    a0 = math.atan2(dy, dx); a1 = math.atan2(t[1], t[0])
    arc = [(h[0]+w*math.cos(a0+(a1-a0)*i/8), h[1]+w*math.sin(a0+(a1-a0)*i/8)) for i in range(9)] if abs(a1-a0) < 2 else [(h[0]+dx*w, h[1]+dy*w), (h[0]+(dx+t[0])*w*.707, h[1]+(dy+t[1])*w*.707), (x+t[0]*w/2, y+t[1]*w/2)]
    s.line([h, arc[0]], w=.3); s.line(arc, w=.12)


def _furn(s, r):
    g = r["poly"].buffer(-.25, join_style="mitre")
    if g.is_empty or g.geom_type != "Polygon":
        return
    u0, v0, u1, v1 = g.bounds
    n, w = r["name"], .12
    put = lambda *a: g.buffer(.05).contains(box(*a)) and (s.poly(box(*a), "#fff", "#5d6b78", w) or True)
    if "침실" in n:
        if put(u0+.1, v1-2.05, u0+1.6, v1-.05):
            put(u0+.2, v1-.5, u0+1.5, v1-.15)
    elif "거실" in n or "원룸" in n:
        put(u0+.1, v0+.3, u0+.95, v0+2.3) and put(u0+1.4, v0+.9, u0+2, v0+1.8)
        put(u1-1.9, v0+.6, u1-.7, v0+1.4)
        put(u1-2.6, v1-.6, u1-.05, v1-.02)
    elif "욕실" in n or "화장실" in n:
        put(u0+.05, v1-.65, u0+.45, v1-.02); put(u1-.6, v0+.1, u1-.1, v0+.55)
    elif "사무" in n:
        for i in range(int((u1-u0-1)//3.2)):
            for j in range(int((v1-v0-1.5)//3)):
                put(u0+.8+i*3.2, v0+1+j*3, u0+2.2+i*3.2, v0+1.7+j*3) and put(u0+.8+i*3.2, v0+1.7+j*3, u0+2.2+i*3.2, v0+2.4+j*3)


def plan(b, f, wmm=180, hmm=120):
    S = b["site"]; ground = f["no"] == 1; late = []
    hull = unary_union([x["poly"] for x in b["floors"]])
    B = (S["poly"] if ground else hull).bounds
    s = Svg(B[0]-2.2, B[1]-(S["road_width"]*.55+1 if ground else 2.2), B[2]+2.2, B[3]+2.2, wmm, hmm)
    if ground:
        w = S["road_width"]
        s.poly(box(s.x0, -w, s.x0+s.W, 0), "#eceff2", "none"); s.text((B[0]+B[2])/2, -min(w/2, s.k*5+.6), f"전면 도로 (너비 {w:g}m)", 3)
        s.poly(S["poly"], "#f7f9f4", RED, .5, (4, 1.2, .8, 1.2))
        for i, c in enumerate(b["stalls"]):
            s.poly(c, "#fff", BLUE, .25); x, y = c.centroid.coords[0]; s.text(x, y, f"P{i+1}", 3, color=BLUE)
        s.poly(b["walk"], "#f4ead9", "none")
        if len(b["floors"]) > 1:
            s.poly(b["floors"][1]["poly"], "none", INK, .2, (2, 1))
    else:
        below = b["floors"][f["no"]-2]["poly"] if f["no"] > 1 else None
        if below is not None:
            dk = below.difference(f["poly"])
            s.poly(dk, "#f4ead9", "#5d6b78", .2)
            for g in getattr(dk, "geoms", [dk]):
                if g.area > 4:
                    q = core.max_rect(g)               # 가장 넓은 부분 한가운데에 적는다
                    if q and min(q[2]-q[0], q[3]-q[1]) > 1.1:
                        late.append(((q[0]+q[2])/2, (q[1]+q[3])/2, f"테라스 {g.area:.0f}㎡", 2.3, 90 if q[2]-q[0] < 14*s.k else 0))
    p = f["enc"]
    s.poly(p, "#fff", "none")
    cb = box(*b["core"]["rect"])
    for r in f["rooms"]:
        inner = r["poly"]
        s.poly(inner, "#fdf7ec" if "거실" in r["name"] or "원룸" in r["name"] else "#eef4f9" if "욕실" in r["name"] or "화장실" in r["name"] else "#fff", INK, .45)
        _furn(s, r)
    s.poly(p.difference(p.buffer(-.25, join_style="mitre")), INK, w=.1)
    for a, q in core.edges(p):                                   # 창
        L = math.dist(a, q); d = ((q[0]-a[0])/L, (q[1]-a[1])/L); n = (-d[1], d[0])
        for x0, x1, lo, hi in core.windows(b, f, a, q):
            P = lambda t, o: (a[0]+d[0]*t+n[0]*o, a[1]+d[1]*t+n[1]*o)
            s.poly(Polygon([P(x0, 0), P(x1, 0), P(x1, .25), P(x0, .25)]), "#fff", INK, .12); s.line([P(x0, .125), P(x1, .125)], BLUE, .3)
    _core(s, b, f, None)
    for c in b["cols"] if ground else []:
        s.poly(c, INK)
    for r in f["rooms"]:                                         # 실 이름
        g = r["poly"]; m = g.centroid; c = m if g.area > .97*g.envelope.area else polylabel(g, .2)
        w = g.bounds[2]-g.bounds[0]
        mm = min(3.1, max(1.9, w/s.k/max(len(r["name"])*.95, 1)))
        s.text(c.x, c.y+mm*.65*s.k, r["name"], mm, bold=True); s.text(c.x, c.y-mm*.75*s.k, f"{g.area:.1f}㎡", mm*.85)
    for x, y, t, mm, rot in late:
        s.text(x, y, t, mm, rot=rot)
    u0, v0, u1, v1 = p.bounds
    o = 3 if ground else 5
    bb = b["floors"][f["no"]-2]["poly"].bounds if f["no"] > 1 else p.bounds   # 아래층 테라스 바깥으로 치수선을 뺀다
    s.dim((u0, v1), (u1, v1), o+max(0, bb[3]-v1)/s.k); s.dim((u0, v0), (u0, v1), o+max(0, u0-bb[0])/s.k)
    if ground:
        x0, y0, x1, y1 = S["poly"].bounds
        for a, q in core.edges(S["poly"]):
            m = ((a[0]+q[0])/2, (a[1]+q[1])/2); L = math.dist(a, q); nn = ((q[1]-a[1])/L, -(q[0]-a[0])/L)
            if L > 3:
                r = math.degrees(math.atan2(q[1]-a[1], q[0]-a[0])); r = r-180 if r > 91 else r+180 if r < -89 else r
                s.text(m[0]+nn[0]*2.2*s.k, m[1]+nn[1]*2.2*s.k, f"{L:.2f}m", 2.4, color=RED, rot=r)
    s.north(S["north"]); s.scale()
    return s.svg()


FACES = {"정면도": (0, -1), "우측면도": (1, 0), "배면도": (0, 1), "좌측면도": (-1, 0)}


def elevation(b, face, wmm=180, hmm=100):
    d = FACES[face]
    X = {"정면도": lambda x, y: x, "배면도": lambda x, y: -x, "우측면도": lambda x, y: y, "좌측면도": lambda x, y: -y}[face]
    hull = unary_union([f["poly"] for f in b["floors"]]); H = b["height"]
    xs = [X(x, y) for x, y in hull.exterior.coords]
    lo, hi = min(xs), max(xs)
    s = Svg(lo-3.5, -1.6, hi+5.5, H+1.6, wmm, hmm)
    col = {"white": "#f6f4ef", "concrete": "#dcdcd8", "brick": "#e3b7a5", "wood": "#e5c9a5", "black": "#9aa1a8", "dark": "#4a535c", "floor": "#eee", "ceiling": "#fff", "glass": "#cfe1ee",
           "roof": "#ddd", "deck": "#e5d3ba", "lamp": "#fff6dc", "rail": "#e3eff5"}
    L = []
    for q in core.solids(b):
        if q["m"] in ("lamp", "ceiling", "floor"):
            continue
        a = [X(*p) for p in q["p"]]; dep = max(p[0]*d[0]+p[1]*d[1] for p in q["p"])
        L.append((dep, min(a), max(a), q["z0"], q["z1"], q["m"]))
    pat = {"brick": "벽돌", "wood": "목재"}
    for dep, a, c, z0, z1, m in sorted(L, key=lambda t: t[0]):
        if c-a > .01:
            s.o.append(f'<rect x="{a-s.x0:.3f}" y="{s.y1-z1:.3f}" width="{c-a:.3f}" height="{z1-z0:.3f}" fill="{col[m]}"' + (f' stroke="{INK}" stroke-width="{.12*s.k:.3f}"' if m in ("glass", "dark", "rail") else f' stroke="{col[m]}" stroke-width="{.05*s.k:.3f}"') + '/>')
    last = {}
    for f in b["floors"]:                                         # 외곽선
        for a, q in core.edges(f["enc"] if f["no"] == 1 else f["poly"]):
            n = (q[1]-a[1])*d[0]-(q[0]-a[0])*d[1]
            if n > .9*math.dist(a, q):
                x0, x1 = sorted((X(*a), X(*q))); s.poly(box(x0, f["z"], x1, f["z"]+f["h"]), "none", INK, .28)
    s.line([(s.x0, 0), (s.x0+s.W, 0)], w=.7)
    for f in b["floors"]:
        s.line([(hi+.3, f["z"]), (hi+2.2, f["z"])], w=.15); s.text(hi+2.4, f["z"]+(1.8*s.k if f["no"] == 1 else 0), f"{f['no']}층 +{f['z']:.1f}", 2.5, "start")
    s.line([(hi+.3, H), (hi+2.2, H)], w=.15); s.text(hi+2.4, H, f"지붕 +{H:.1f}", 2.5, "start")
    s.dim((lo, 0), (lo, H), 6); s.scale()
    return s.svg()


def section(b, wmm=180, hmm=100):
    """정북 방향으로 자른 단면과 일조 사선."""
    S, n = b["site"], b["site"]["north"]
    top = b["floors"][-1]["poly"].centroid
    ln = LineString([(top.x-n[0]*200, top.y-n[1]*200), (top.x+n[0]*200, top.y+n[1]*200)])
    X = lambda p: (p[0]-top.x)*n[0]+(p[1]-top.y)*n[1]
    cut = lambda g: [sorted((X(q.coords[0]), X(q.coords[-1]))) for q in getattr(ln.intersection(g), "geoms", [ln.intersection(g)]) if q.geom_type == "LineString" and not q.is_empty]
    (p0, p1), H = max(cut(S["net"]), key=lambda t: t[1]-t[0]), b["height"]
    s = Svg(p0-4, -2, p1+6, H+4, wmm, hmm)
    s.poly(box(s.x0, -1.2, s.x0+s.W, 0), "#e9e4d8", "none"); s.line([(s.x0, 0), (s.x0+s.W, 0)], w=.7)
    for i, f in enumerate(b["floors"]):
        for a, c in cut(f["enc"] if i == 0 else f["poly"]):
            s.poly(box(a, f["z"], c, f["z"]+f["h"]), "#fff", INK, .3)
            s.poly(box(a, f["z"]+f["h"]-.3, c, f["z"]+f["h"]), INK, w=.1)
            s.text((a+c)/2, f["z"]+f["h"]/2, f"{f['no']}층 {f['use']}", 3)
        if i == 0 and len(b["floors"]) > 1:
            for a, c in cut(b["floors"][1]["poly"]):
                s.poly(box(a, f["h"]-.3, c, f["h"]), INK, w=.1)
    for x, t in ((p0, "남측 경계"), (p1, "북측 경계")):
        s.line([(x, 0), (x, H+2.6)], RED, .35, (4, 1.2, .8, 1.2)); s.text(x, H+3.1, t, 2.7, color=RED)
    if law.sunlight_applies(b["brief"]["zone"]):
        e = p1+S["north_road"]; T = H+2
        pts = [(e-1.5, 0), (e-1.5, 10), (e-5, 10)] + ([(e-T/2, T)] if T > 10 else [])
        s.line(pts, BLUE, .6, (3, 1)); s.text(e-1.5+.3, 5, "1.5m", 2.6, "start", BLUE)
        s.text(e-5-.2, 10.6 if T > 10 else 9.4, "정북 일조 사선", 2.8, "start" if T > 10 else "end", BLUE, True)
    s.dim((p0, 0), (p0, H), 5); s.scale()
    return s.svg()


def siteplan(b, sc, wmm=180, hmm=120, r=46):
    """배치도: 대지, 건물 지붕, 도로, 주변 건물."""
    S = b["site"]; c = S["poly"].centroid
    s = Svg(c.x-r*wmm/hmm, c.y-r, c.x+r*wmm/hmm, c.y+r, wmm, hmm)
    win = box(s.x0, s.y1-s.H, s.x0+s.W, s.y1)
    s.poly(win, "#f8f7f3", "none")
    for g in sc["site"]:
        if g["m"] == "asphalt":
            s.poly(Polygon(g["p"], g["h"]).intersection(win), "#dfe3e7", "none")
    for g in sc["context"]:
        s.poly(Polygon(g["p"]).buffer(0).intersection(win), "#e6e0d3", "#8a8577", .2)
    s.poly(S["poly"], "#eaf1e1", RED, .7)
    for f in b["floors"]:
        s.poly(f["poly"], "#bcd3e6", BLUE, .35)
    s.text(c.x, c.y, "계획 건물", 3.2, bold=True)
    s.north(S["north"]); s.scale()
    return s.svg()


def dxf(b, path):
    """캐드 파일: 층별 평면을 옆으로 나란히 놓고 레이어를 나눈다(단위 mm)."""
    import ezdxf
    D = ezdxf.new("R2010", setup=True); D.units = 4; M = D.modelspace()
    D.styles.new("KR", dxfattribs={"font": "malgun.ttf"})
    for n, c in (("대지경계", 1), ("벽체", 7), ("실구획", 8), ("코어", 6), ("창호", 5), ("주차", 4), ("기둥", 3), ("문자", 2), ("상부외곽", 9)):
        D.layers.add(n, color=c)
    W = (b["site"]["poly"].bounds[2]-b["site"]["poly"].bounds[0]+12)*1000
    for i, f in enumerate(b["floors"]):
        pl = lambda g, lay: [M.add_lwpolyline([(x*1000+i*W, y*1000) for x, y in r.coords[:-1]], close=True, dxfattribs={"layer": lay})
                             for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and not q.is_empty for r in [q.exterior, *q.interiors]]
        tx = lambda x, y, t, h=250: M.add_text(t, height=h, dxfattribs={"layer": "문자", "style": "KR"}).set_placement((x*1000+i*W, y*1000))
        pl(b["site"]["poly"], "대지경계"); pl(f["enc"], "벽체"); pl(f["enc"].buffer(-.25, join_style="mitre"), "벽체"); pl(box(*b["core"]["rect"]), "코어")
        for r in f["rooms"]:
            pl(r["poly"], "실구획"); c = r["poly"].representative_point(); tx(c.x-1, c.y, f"{r['name']} {r['poly'].area:.1f}㎡")
        for a, q in core.edges(f["enc"]):
            L = math.dist(a, q); d = ((q[0]-a[0])/L, (q[1]-a[1])/L); n = (-d[1]*.125, d[0]*.125)
            for x0, x1, *_ in core.windows(b, f, a, q):
                M.add_line(*[((a[0]+d[0]*t+n[0])*1000+i*W, (a[1]+d[1]*t+n[1])*1000) for t in (x0, x1)], dxfattribs={"layer": "창호"})
        if f["no"] == 1:
            for g in b["stalls"]:
                pl(g, "주차")
            for g in b["cols"]:
                pl(g, "기둥")
            if len(b["floors"]) > 1:
                pl(b["floors"][1]["poly"], "상부외곽")
        tx(0, -3, f"{f['no']}층 평면도  {f['use']}  {f['area']:.1f}㎡", 500)
    D.saveas(path)
