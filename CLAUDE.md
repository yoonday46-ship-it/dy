# 작업 안내

- 흐름도·일정표·조직도·차트는 `seecode` 스킬, 제품이나 개념을 움직이는 입체 그림으로 보여 줄 때는 `anatomy` 스킬을 쓴다.
- SeeCode 설정은 `.seecode/config.json`에 있다(연한 바탕, 진한 글자, 한글 글꼴, 로고 없음). 다시 묻지 않는다.
- SeeCode 도표는 항상 `"lang":"ko"`, `"legend":false`로 만든다. 범례가 필요하면 이름을 한글로 바꾼다.
- 도표를 만든 뒤 `node tools/a4.mjs diagrams/이름.html`로 A4 한 장 PDF를 만든다. 채움률이 80%보다 낮으면 행과 열을 다시 배치한다(가로는 3열 3행 정도가 알맞다).
- PDF를 이미지로 열어 오타, 글자와 선의 겹침, 잘림을 눈으로 확인한 뒤 전달한다.
- 두 스킬은 MIT 라이선스이며 각 폴더의 `LICENSE`를 지우지 않는다. 원본: Aryanutkarsh/SeeCode 827744b, wheresryan22/anatomy 1482e84(테스트와 예시 PDF는 뺌).
