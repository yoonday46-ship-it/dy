"""주소 → 좌표·필지·용도지역·주변 건물·위성사진. 받지 못한 것은 이유를 notes에 남긴다."""
import io, json, math, os, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from shapely.geometry import LineString, Polygon, shape

UA = {"User-Agent": "arch-design-mcp/1.0"}


def _get(url, timeout=25, data=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA, data=data), timeout=timeout) as r:
        return r.read()


def proj(lat0, lon0):
    kx, ky = 111320*math.cos(math.radians(lat0)), 110950.0
    return (lambda lon, lat: ((lon-lon0)*kx, (lat-lat0)*ky)), (lambda x, y: (lon0+x/kx, lat0+y/ky))


def _vw(path, **q):
    q.update(key=os.environ["VWORLD_KEY"], format="json")
    if os.environ.get("VWORLD_DOMAIN"):
        q["domain"] = os.environ["VWORLD_DOMAIN"]
    r = json.loads(_get(f"https://api.vworld.kr/req/{path}?" + urllib.parse.urlencode(q)))["response"]
    if r["status"] != "OK":
        raise ValueError(r.get("error", {}).get("text") or r["status"])
    return r["result"]


def geocode(address, notes):
    if os.environ.get("VWORLD_KEY"):
        err = ""
        for t in ("parcel", "road"):
            try:
                p = _vw("address", service="address", request="getcoord", version="2.0", crs="epsg:4326", address=address, type=t)["point"]
                return float(p["y"]), float(p["x"]), "브이월드 주소 검색"
            except Exception as e:
                err = str(e)[:80]
        notes.append(f"브이월드 주소 검색 실패: {err}")
    else:
        notes.append("VWORLD_KEY가 없어 필지 경계와 용도지역을 자동으로 받지 못했습니다. 토지이음(eum.go.kr)에서 확인해 입력하십시오.")
    try:
        r = json.loads(_get("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": address, "format": "json", "limit": 1, "countrycodes": "kr"})))
        if r:
            return float(r[0]["lat"]), float(r[0]["lon"]), "OpenStreetMap 주소 검색(위치가 대략적일 수 있음)"
        notes.append("OpenStreetMap에서 주소를 찾지 못했습니다.")
    except Exception as e:
        notes.append(f"OpenStreetMap 주소 검색 실패: {str(e)[:80]}")
    return None


def parcel(lat, lon, notes):
    """브이월드 연속지적도·용도지역. (경계[[동,북]..], 정보)"""
    if not os.environ.get("VWORLD_KEY"):
        return None, {}
    fwd, _ = proj(lat, lon)
    q = dict(service="data", request="GetFeature", geomFilter=f"POINT({lon} {lat})", crs="EPSG:4326", size=10)
    poly, info = None, {}
    try:
        f = _vw("data", data="LP_PA_CBND_BUBUN", geometry="true", **q)["featureCollection"]["features"][0]
        g = shape(f["geometry"])
        g = max(g.geoms, key=lambda x: x.area) if g.geom_type == "MultiPolygon" else g
        poly = [list(fwd(x, y)) for x, y in g.exterior.coords[:-1]]
        info.update({"지번": f["properties"].get("addr", ""), "공시지가": f["properties"].get("jiga", "")})
    except Exception as e:
        notes.append(f"필지 경계 조회 실패: {str(e)[:80]}")
    try:
        z = [f["properties"].get("uname", "") for f in _vw("data", data="LT_C_UQ111", geometry="false", **q)["featureCollection"]["features"]]
        info["용도지역"] = z[0]
        if len(set(z)) > 1:
            notes.append("용도지역이 둘 이상 걸칩니다: " + ", ".join(sorted(set(z))) + ". 면적별 안분을 확인하십시오.")
    except Exception as e:
        notes.append(f"용도지역 조회 실패: {str(e)[:80]}")
    return poly, info


WIDTH = {"motorway": 25, "trunk": 25, "primary": 22, "secondary": 16, "tertiary": 11, "residential": 6, "unclassified": 6, "service": 4, "living_street": 5}


def surroundings(lat, lon, notes, r=110):
    """OpenStreetMap의 건물과 도로. 높이 정보가 없으면 3층(10m)으로 가정한다."""
    fwd, inv = proj(lat, lon)
    (w, s), (e, n) = inv(-r, -r), inv(r, r)
    try:
        root = ET.fromstring(_get(f"https://api.openstreetmap.org/api/0.6/map?bbox={w:.6f},{s:.6f},{e:.6f},{n:.6f}", 40))
    except Exception as ex:
        notes.append(f"주변 건물·도로 조회 실패: {str(ex)[:80]}")
        return [], []
    node = {x.get("id"): fwd(float(x.get("lon")), float(x.get("lat"))) for x in root.iter("node")}
    B, R, guess = [], [], 0
    for w in root.iter("way"):
        t = {x.get("k"): x.get("v") for x in w.iter("tag")}
        p = [node[x.get("ref")] for x in w.iter("nd") if x.get("ref") in node]
        num = lambda v: float(str(v).split()[0].split(";")[0].replace("m", ""))
        if "building" in t and len(p) > 3:
            try:
                h = num(t["height"]) if "height" in t else num(t["building:levels"])*3.4
            except (KeyError, ValueError):
                h, guess = 10.0, guess+1
            q = Polygon(p).buffer(0)
            if q.geom_type == "Polygon" and q.area > 10 and q.centroid.distance(Polygon([(-1, -1), (1, -1), (1, 1)])) < r*1.3:
                B.append({"p": [list(c) for c in q.exterior.coords[:-1]], "h": h, "name": t.get("name", "")})
        elif t.get("highway") in WIDTH and len(p) > 1:
            try:
                wd = num(t["width"]) if "width" in t else num(t["lanes"])*3.2
            except (KeyError, ValueError):
                wd = WIDTH[t["highway"]]
            R.append({"l": [list(c) for c in p], "w": wd, "name": t.get("name", "")})
    if guess:
        notes.append(f"주변 건물 {len(B)}동 중 {guess}동은 높이 정보가 없어 10m로 가정했습니다.")
    if len(B) < 5:
        notes.append("이 주변은 OpenStreetMap에 등록된 건물이 적어 실제와 다르게 비어 보일 수 있습니다.")
    return B, R


def satellite(lat, lon, path, notes, half=75, z=18):
    """위성사진(Esri World Imagery)을 half m 범위로 잘라 저장한다."""
    from PIL import Image
    n = 2**z
    X = (lon+180)/360*n
    Y = (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n
    mpt = 40075016.686*math.cos(math.radians(lat))/n  # 타일 한 장의 폭(m)
    k = half/mpt
    x0, x1, y0, y1 = int(X-k), int(X+k), int(Y-k), int(Y+k)
    try:
        im = Image.new("RGB", ((x1-x0+1)*256, (y1-y0+1)*256))
        for x in range(x0, x1+1):
            for y in range(y0, y1+1):
                im.paste(Image.open(io.BytesIO(_get(f"https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"))), ((x-x0)*256, (y-y0)*256))
        b = [int((X-k-x0)*256), int((Y-k-y0)*256), int((X+k-x0)*256), int((Y+k-y0)*256)]
        im.crop(b).resize((1200, 1200), Image.LANCZOS).save(path, quality=90)
        return half
    except Exception as e:
        notes.append(f"위성사진 조회 실패: {str(e)[:80]}")
        return None
