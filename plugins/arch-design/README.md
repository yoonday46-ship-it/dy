# 건축 기획설계 자동화 (arch-design)

대지 주소와 조건을 넣으면 대지 분석 → 법규 검토 → 설계안 3개 → 도면 → 3D 모델 → 실사 렌더링 → A4 검토서를 만든다.

## 쓰는 방법

**Claude에게 말로 시키기.** 이 저장소를 연 Claude Code에서 예를 들어 이렇게 쓴다.

> 대지면적 300㎡, 제2종일반주거지역, 남쪽 6m 도로. 1층 카페, 위는 사무실. 벽돌 느낌으로 설계안 만들어줘.

**내 컴퓨터에서 입력 화면으로 쓰기.** [uv](https://docs.astral.sh/uv)를 설치한 뒤 실행하면 브라우저에 입력 화면이 열린다.

```bash
uv run --no-project --script plugins/arch-design/server/studio.py web
```

처음 렌더링할 때 Blender 엔진(약 400MB)을 한 번 내려받는다. 결과는 실행한 폴더의 `건축기획/프로젝트이름`에 쌓인다.

## 주소만으로 필지를 찾으려면

[브이월드](https://www.vworld.kr)에서 무료 인증키를 받아 환경 변수 `VWORLD_KEY`에 넣는다. 키에 도메인을 등록했으면 `VWORLD_DOMAIN`도 넣는다. 키가 없으면 주소로 위치, 주변 건물, 위성사진까지만 찾고 대지면적과 용도지역은 직접 입력한다.

브이월드와 국가법령정보센터는 해외 클라우드 접속을 끊는 것으로 보인다(2027. 1. 1. Claude 클라우드에서 확인). 자동 조회는 국내 인터넷에 연결된 내 컴퓨터에서 쓴다. 브이월드 연결 코드는 모의 응답으로만 시험했으며 실제 키로는 아직 확인하지 않았다.

## 나오는 파일

| 파일 | 내용 |
|---|---|
| `이름_검토서.pdf` | A4 출력용 보고서 |
| `3D모델.html` | 돌려 보고 층별로 잘라 보는 모델(인터넷 불필요) |
| `도면/*.svg`, `도면/*.dxf` | 평면도, 입면도, 단면도와 캐드 파일 |
| `렌더/*.jpg`, `*_모델.glb` | 렌더링 그림, 블렌더·스케치업용 모델 |

## 자료와 한계

- 건폐율과 용적률은 사용자 입력값, 조례(서울·용인 일부), 시행령 상한 순으로 쓰며 근거를 표에 적는다. 다른 지역 조례는 `server/law.py`의 `ORDINANCE`에 더한다.
- 주변 건물·도로는 OpenStreetMap 기여자(ODbL), 위성사진은 Esri World Imagery다. 외부에 배포할 때는 각 이용 조건을 확인한다.
- 글꼴은 함렛(OFL), 3D 뷰어는 three.js(MIT)를 쓴다.
- 기획 검토용이며 인허가 도서가 아니다.

## 시험

```bash
uv run --no-project --with shapely --with numpy --with ezdxf --with pillow --with "mcp<2" python plugins/arch-design/tests/test_arch.py
```
