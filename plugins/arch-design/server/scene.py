"""건물 + 대지 + 주변을 하나의 3D 장면(JSON)으로 묶는다. 렌더러와 웹 뷰어가 같은 파일을 읽는다."""
import math, random
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
import core

EX = lambda g: [[round(x, 2), round(y, 2)] for x, y in g.exterior.coords[:-1]]


def make(b, neighbors=(), roads=()):
    S = b["site"]
    P, net, w = S["poly"], S["net"], S["road_width"]
    u0, v0, u1, v1 = P.bounds
    rnd = random.Random(7)
    sol = core.solids(b)
    ctx, flat = [], []
    add = lambda g, z0, z1, m: [flat.append({"p": EX(x), "h": [[[round(a, 2), round(c, 2)] for a, c in r.coords[:-1]] for r in x.interiors], "z0": z0, "z1": z1, "m": m})
                                for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon" and x.area > .05]
    front = box(u0-90, -w, u1+90, 0)                      # 대지 앞 도로(입력한 폭)
    real = bool(neighbors or roads)
    rd = []
    for r in roads:
        l = LineString([core.to_uv(S, *p) for p in r["l"]])
        g = l.buffer(r["w"]/2, cap_style="flat").intersection(box(-130, -130, 130+u1, 130+v1))
        if not g.is_empty and not g.buffer(.5).contains(front.centroid):
            rd.append(g)
    rd = unary_union(rd).difference(P.buffer(.3)) if rd else Polygon()
    probe = box(u0-15, -w-2, u1+15, 0)
    near = probe.intersection(rd).area > probe.area*.4     # 실제 도로가 앞길을 이미 덮으면 대지 앞만 보강
    if neighbors:                                          # 실제 건물을 가로지르지 않게 앞길을 자른다
        near_b = unary_union([Polygon([core.to_uv(S, *p) for p in n["p"]]).buffer(1.5) for n in neighbors])
        cutf = front.intersection(box(u0-45, -w, u1+45, 0)).difference(near_b)
        front = max(getattr(cutf, "geoms", [cutf]), key=lambda g: -g.distance(Point((u0+u1)/2, -w/2)))
    road = unary_union([rd, box(u0-4, -w, u1+4, 0) if near else front])
    add(road.difference(P), 0, .02, "asphalt")
    if not near:
        add(box(front.bounds[0], -w-1.5, front.bounds[2], -w).difference(rd), 0, .12, "paving")
        if w >= 6:
            for i in range(math.ceil((front.bounds[0]-u0)/5), int((front.bounds[2]-u0-2.4)/5)+1):
                add(box(u0+i*5, -w/2-.06, u0+i*5+2.4, -w/2+.06), .02, .026, "line")
    if neighbors:
        for n in neighbors:
            q = Polygon([core.to_uv(S, *p) for p in n["p"]]).buffer(0)
            if q.geom_type == "Polygon" and q.intersection(P).area < .12*q.area:
                q = q.difference(unary_union([P.buffer(.4), box(u0-3, -w, u1+3, 0)]))
                q = max(q.geoms, key=lambda g: g.area) if q.geom_type == "MultiPolygon" else q
                if q.area > 12:
                    ctx.append({"p": EX(q), "z0": 0, "z1": max(3, n["h"]), "m": "ctx"})
    else:                                                  # 위치를 모를 때의 가상 배경
        for row, vv in enumerate((-w-3, v1+1.5, v1+18)):
            u = u0-58
            while u < u1+50:
                a, d, h = rnd.uniform(9, 15), rnd.uniform(9, 13), rnd.choice((6.6, 9.9, 9.9, 13.2))
                ctx.append({"p": EX(box(u, vv-d, u+a, vv) if row == 0 else box(u, vv, u+a, vv+d)), "z0": 0, "z1": h, "m": "ctx"}); u += a+rnd.uniform(1.5, 4)
        for s in (-1, 1):
            for k in range(3):
                x = u0-2-14*(k+1) if s < 0 else u1+2+14*k
                ctx.append({"p": EX(box(x, 1, x+12, max(8, v1-3))), "z0": 0, "z1": rnd.choice((6.6, 9.9, 13.2)), "m": "ctx"})
    hull = unary_union([f["poly"] for f in b["floors"]])
    used = unary_union([b["floors"][0]["enc"], b["walk"]]+b["stalls"]+b["cols"])
    add(P, 0, .05, "paving")
    green = P.buffer(-.15).difference(unary_union([used, hull if b["ground"] != "주거" else used]).buffer(.35, join_style="mitre")).buffer(-.3).buffer(.3)
    if b["ground"] != "주거":                              # 가게 앞과 출입 동선은 포장으로 남긴다
        green = green.difference(box(u0, -1, u1, hull.bounds[1]+.1)) if b["floors"][0]["use"] != "필로티 주차장" else green
    add(green, .05, .14, "grass")
    for s in b["stalls"]:
        ring = s.buffer(-.03).difference(s.buffer(-.11, join_style="mitre"))
        add(ring, .05, .058, "line")
    trees = []
    allb = unary_union([Polygon(c["p"]) for c in ctx]+[hull]) if ctx else hull
    for g in getattr(green, "geoms", [green]):
        if g.is_empty:
            continue
        x0, y0, x1, y1 = g.bounds
        for _ in range(60):
            p = Point(rnd.uniform(x0, x1), rnd.uniform(y0, y1))
            if g.buffer(-.25).contains(p) and hull.distance(p) > .9 and all(math.dist((p.x, p.y), t[:2]) > 2.6 for t in trees) and len(trees) < 10:
                trees.append([round(p.x, 2), round(p.y, 2), round(rnd.uniform(2.6, 4.2), 2)])
    for i in range(-5, 7):                                  # 가로수(배경)
        p = Point((u0+u1)/2+i*13+6, -w-.9)
        if allb.distance(p) > 1.2 and not road.buffer(-.1).contains(p):
            trees.append([round(p.x, 2), round(p.y, 2), round(rnd.uniform(5, 7), 2)])
    n = S["north"]
    east = (n[1], -n[0])
    best, sun = -9, None                                    # 남동~남서 사이에서 정면을 비스듬히 비추는 방위
    for az in range(110, 251, 10):
        a = math.radians(az)
        d = (east[0]*math.sin(a)+n[0]*math.cos(a), east[1]*math.sin(a)+n[1]*math.cos(a))
        k = -d[1] - abs(abs(d[0])-.6)*.8
        if k > best:
            best, sun = k, (az, [round(x, 4) for x in d])
    return {"name": b["name"], "tone": core.parse_tone(b["tone"]), "solids": sol, "site": flat, "context": ctx, "trees": trees, "real_context": real,
            "north": [round(x, 4) for x in n], "sun_dir": sun[1], "sun_az": sun[0], "height": b["height"], "levels": [round(f["z"]+f["h"], 2) for f in b["floors"]], "bounds": [round(x, 2) for x in hull.bounds], "road_width": w,
            "parcel": EX(P)}
