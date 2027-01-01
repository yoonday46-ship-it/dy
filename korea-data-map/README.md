# 전국 영업 데이터맵

전국 228개 시군구의 등록공장, 태양광, 인구를 비교해 영업 지역을 고르는 지도입니다.

- `index.html`, `regions.json`: 화면용 지도. 웹 서버나 아티팩트로 엽니다.
- `태양광_영업_우선지역_A4.pdf`: 출력용 한 장. `a4.html`을 인쇄한 것입니다.
- `build.py`: 원본 통계를 `regions.json`으로 바꾸는 스크립트입니다.

## 자료 갱신

1. 공공데이터포털에서 15014669(태양광), 15105482(공장), 15097972(인구)를 받습니다.
2. `stat/f15097972.bin`(인구 CSV), `stat/z15105482/4.csv`(공장 CSV), `stat/z15014669/2.xlsx`(기초지자체별 태양광)로 저장합니다.
3. npm `korea-sigungu-geocoding@1.3.1`의 경계를 GeoJSON으로 바꿔 `sgg.json`으로 둡니다.
4. `python3 build.py`를 실행하면 시군구를 합친 `u.json`이 생깁니다. 처음에는 `u_s.json`이 없어 중간에 멈춥니다.
5. 아래 명령으로 경계를 줄인 뒤 `build.py`를 한 번 더 실행합니다.

```bash
npx mapshaper u.json -clean -dissolve k -simplify 2.5% weighted keep-shapes -filter-islands min-area=1500000 -proj '+proj=tmerc +lat_0=38 +lon_0=127.5 +k=0.9996 +ellps=GRS80' -o u_s.json format=geojson precision=100
```

## 계산

여지(MW) = 단독 공장 수 × 전국 평균 자가용 태양광(kW/곳) − 현재 자가용 용량. 음수는 0으로 둡니다. 지역 순서를 정하는 추정치이며 계약 가능 물량이 아닙니다.

한국전력공사 15104908은 제목과 달리 전남 농어촌 사용량이 절반을 넘어 산업용 지표로 쓰지 않았습니다.
