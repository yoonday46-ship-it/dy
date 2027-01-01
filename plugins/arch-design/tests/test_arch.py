"""법규·형상·자료 조회·MCP 연결 시험. 렌더링은 오래 걸려 제외한다."""
import io, json, os, pathlib, random, sys, tempfile, unittest
from unittest import mock
SRV = pathlib.Path(__file__).parents[1]/"server"
sys.path.insert(0, str(SRV))
import core, cost, geo, law, studio
from shapely import affinity
from shapely.ops import unary_union


def brief(S, zone, addr="", uses=("근린생활시설",), **k):
    return {"site_area": S["net"].area, "zone": zone, "uses": list(uses), "floors": k.pop("floors", None), "tone": "벽돌", "setback": 1.0,
            "limits": dict(zip(("bcr", "far", "basis", "level"), law.limits(zone, addr))), **k}


class Law(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(law.limits("제2종일반주거지역", "서울특별시 마포구")[:2], (60, 200))
        self.assertEqual(law.limits("제2종일반주거지역", "부산광역시")[:2], (60, 250))
        self.assertEqual(law.limits("제2종일반주거지역", "부산광역시")[3], "재확인")
        self.assertEqual(law.limits(None, "", 50, 150)[:2], (50, 150))
        with self.assertRaises(ValueError):
            law.limits(None, "")

    def test_zone_name(self):
        self.assertEqual(law.norm_zone("제2종 일반주거지역(7층이하)"), "제2종일반주거지역")
        self.assertIsNone(law.norm_zone(""))

    def test_sunlight(self):
        self.assertEqual([law.sunlight_distance(h) for h in (9, 10, 12, 20)], [1.5, 1.5, 6, 10])

    def test_parking(self):
        self.assertEqual(law.parking({"근린생활시설": 600}), 3)
        self.assertEqual(law.parking({"근린생활시설": 500}), 3)     # 2.5대는 3대
        self.assertEqual(law.parking({"단독주택": 150}), 1)


class Mass(unittest.TestCase):
    def test_random_sites_stay_legal(self):
        """대지·용도·방향을 바꿔도 도형을 다시 잰 값이 법정 한도를 넘지 않는다."""
        rnd = random.Random(1); made = 0
        zones = ["제1종일반주거지역", "제2종일반주거지역", "제3종일반주거지역", "준주거지역", "일반상업지역", "계획관리지역"]
        for k in range(60):
            w, d = rnd.uniform(10, 32), rnd.uniform(11, 34)
            j = lambda: rnd.uniform(-1.5, 1.5)
            P = affinity.rotate(core.Polygon([(j(), j()), (w+j(), j()), (w+j(), d+j()), (j(), d+j())]), rnd.uniform(0, 90))
            S = core.make_site(list(P.exterior.coords)[:-1], rnd.choice(list(core.DIRS)), rnd.choice((3, 4, 6, 8)))
            B = brief(S, rnd.choice(zones), rnd.choice(("서울", "")), rnd.choice((["근린생활시설"], ["근린생활시설", "다가구주택"], ["다세대주택"], ["단독주택"], ["업무시설"])), max_floors=12)
            for sp in core.PRESETS:
                try:
                    b = core.build(S, B, sp)
                except ValueError:
                    continue
                made += 1
                cov, gfa = unary_union([f["poly"] for f in b["floors"]]).area, sum(f["enc"].area for f in b["floors"])
                self.assertLessEqual(cov, B["site_area"]*B["limits"]["bcr"]/100+.05)
                self.assertLessEqual(gfa, B["site_area"]*B["limits"]["far"]/100+.05)
                self.assertNotIn("부적합", [c["판정"] for c in b["checks"]], (k, sp["name"], b["checks"]))
                cb = core.box(*b["core"]["rect"])
                for f in b["floors"]:
                    self.assertTrue(f["enc"].buffer(.05).contains(cb))
                    if law.sunlight_applies(B["zone"]):   # 꼭짓점에서 정북으로 잰 거리를 직접 확인
                        need = max(0, law.sunlight_distance(f["z"]+f["h"])-S["north_road"])
                        for x, y in f["poly"].exterior.coords:
                            r = core.LineString([(x, y), (x+S["north"][0]*need, y+S["north"][1]*need)])
                            self.assertTrue(S["net"].buffer(.05).contains(r))
                for a in b["stalls"]:
                    self.assertTrue(S["net"].buffer(.01).contains(a)); self.assertFalse(a.buffer(-.01).intersects(b["floors"][0]["enc"]))
        self.assertGreater(made, 110)

    def test_checker_catches_violation(self):
        S = core.make_site([[0, 0], [15, 0], [15, 20], [0, 20]]); b = core.build(S, brief(S, "제2종일반주거지역", "서울"), core.PRESETS[0])
        b["floors"][-1]["poly"] = b["floors"][-1]["enc"] = core.box(0, 0, 15, 20)
        r = {c["항목"]: c["판정"] for c in core.check(b)}
        self.assertEqual((r["건폐율"], r["정북 일조"], r["경계선 이격"]), ("부적합",)*3)

    def test_narrow_road_setback(self):
        S = core.make_site([[0, 0], [15, 0], [15, 20], [0, 20]], "남", 3)
        self.assertAlmostEqual(S["net"].area, 15*19.5)

    def test_directions(self):
        for d, v in core.DIRS.items():
            S = core.make_site([[0, 0], [15, 0], [15, 20], [0, 20]], d)
            self.assertAlmostEqual(S["poly"].area, 300); self.assertAlmostEqual(S["poly"].bounds[1], 0, 6)


class Cost(unittest.TestCase):
    def bld(self, *uses, **k):
        S = core.make_site([[0, 0], [15, 0], [15, 20], [0, 20]]); return core.build(S, brief(S, "제2종일반주거지역", "서울", uses), {**core.PRESETS[0], **k})

    def test_by_hand(self):
        """입력 단가로 계산한 금액을 식을 따로 세워 맞춰 본다."""
        b = self.bld("업무시설", ground="전체"); o = dict(unit_py=1000, civil=5000, design_rate=5, supervision_rate=2, etc_rate=3, reserve_rate=5)
        w = b["gfa"]/3.305785*1000+5000
        self.assertAlmostEqual(cost.estimate(b, o)["total"][1], w*(1.15+.0316*1.10+.1*1.07), delta=5)

    def test_levels_and_flags(self):
        e = cost.estimate(self.bld("근린생활시설", "다가구주택"))
        self.assertTrue(e["total"][0] < e["total"][1] < e["total"][2])
        self.assertEqual(e["total"], [sum(r[1][i] for r in e["rows"]) for i in range(3)])
        self.assertTrue(any("85㎡" in n for n in e["notes"]) and any("철거" in n for n in e["notes"]))
        self.assertTrue(any("공개 단가를 찾지 못해" in n for n in cost.estimate(self.bld("의료시설"))["notes"]))
        for bad in ({"unit_py": 8500000}, {"civil": -1}, {"평당": 800}, {"reserve_rate": "5"}):
            with self.assertRaises(ValueError):
                cost.options(bad)


class Studio(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        p = mock.patch.dict(os.environ, {"ARCH_OUT": self.t.name}); p.start(); self.addCleanup(p.stop)
        os.environ.pop("VWORLD_KEY", None)

    def test_missing_values_are_asked_not_invented(self):
        with self.assertRaisesRegex(ValueError, "대지 크기"):
            studio.analyze("가", use_map=False, zone="제2종일반주거지역")
        with self.assertRaisesRegex(ValueError, "용도지역"):
            studio.analyze("가", use_map=False, site_area=300)

    def test_vworld_parcel(self):
        """브이월드 응답 모양(모의)으로 필지·용도지역이 이어지는지 본다."""
        lon, lat = 127.0, 37.5; d = .0001
        ring = [[lon-d, lat-d], [lon+d, lat-d], [lon+d, lat+d], [lon-d, lat+d], [lon-d, lat-d]]

        def fake(url, *a, **k):
            if "req/address" in url:
                r = {"point": {"x": str(lon), "y": str(lat)}}
            elif "LP_PA_CBND_BUBUN" in url:
                r = {"featureCollection": {"features": [{"geometry": {"type": "MultiPolygon", "coordinates": [[ring]]}, "properties": {"addr": "시험동 1", "jiga": "5000000"}}]}}
            elif "LT_C_UQ111" in url:
                r = {"featureCollection": {"features": [{"properties": {"uname": "제2종일반주거지역"}}]}}
            else:
                raise OSError("차단")
            return json.dumps({"response": {"status": "OK", "result": r}}).encode()
        with mock.patch.dict(os.environ, {"VWORLD_KEY": "x"}), mock.patch.object(geo, "_get", fake):
            r = studio.analyze("나", "서울특별시 시험구 시험동 1", road_side="남", road_width=6)
        self.assertEqual((r["polygon_source"], r["brief"]["zone"], r["brief"]["limits"]["far"]), ("지적도", "제2종일반주거지역", 200))
        self.assertAlmostEqual(r["brief"]["site_area"], 2*d*111320*.79335*2*d*110950, delta=3)
        self.assertTrue(any("위성사진" in n for n in r["notes"]))

    def test_folder_stays_inside(self):
        self.assertEqual(studio.folder("../../etc/x").parent, studio.ROOT())

    def test_mcp_roundtrip(self):
        import anyio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def go():
            p = StdioServerParameters(command=sys.executable, args=[str(SRV/"studio.py")], env={**os.environ, "PYTHONUTF8": "1"})
            async with stdio_client(p) as (r, w), ClientSession(r, w) as s:
                await s.initialize()
                names = {t.name for t in (await s.list_tools()).tools}
                self.assertEqual(names, {"analyze_site", "propose_mass", "make_drawings", "make_model", "render", "estimate_cost", "make_report"})
                a = await s.call_tool("analyze_site", {"project": "시험", "site_area": 300, "zone": "제2종일반주거지역", "road_side": "남", "road_width": 6})
                self.assertFalse(a.isError, a.content)
                b = json.loads((await s.call_tool("propose_mass", {"project": "시험", "designs": [{"name": "계단안", "floors": [{}, {"d": .7, "dv": 1}], "num_floors": 3, "tone": "우드"}]})).content[0].text)
                self.assertEqual((b[0]["안"], b[0]["층수"]), ("계단안", 3))
                for t in ("make_drawings", "make_model"):
                    self.assertFalse((await s.call_tool(t, {"project": "시험"})).isError)
                c = json.loads((await s.call_tool("estimate_cost", {"project": "시험", "unit_py": 850})).content[0].text)
                self.assertTrue(pathlib.Path(c["엑셀"]).is_file())
                self.assertTrue((await s.call_tool("estimate_cost", {"project": "시험", "design": 9})).isError)
                self.assertTrue((await s.call_tool("make_model", {"project": "없음"})).isError)
        anyio.run(go)
        self.assertTrue((pathlib.Path(self.t.name)/"시험"/"도면"/"1안_캐드.dxf").is_file())


if __name__ == "__main__":
    unittest.main()
