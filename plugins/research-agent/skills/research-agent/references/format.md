# report.json 형식

완성된 예시는 `assets/example.json`에 있다.

| 항목 | 내용 |
|---|---|
| `title`, `subtitle`, `date` | 제목, 부제(선택), 조사 일자 |
| `summary` | 핵심 결론 3~5개. 숫자가 있으면 `[1]`처럼 출처 번호를 단다 |
| `questions` | 세부 질문. 각각 `q`(질문)와 `blocks`(내용)를 둔다 |
| `checks` | 교차 확인. `claim`(숫자가 들어간 완전한 문장), `result`, `source`, `note` |
| `unverified` | 확인하지 못한 것 |
| `sources` | `id`, `title`, `publisher`, `date`, `url`, `kind`(1차 또는 2차), `opened`(원문을 열었으면 true) |

`blocks`에 넣는 것 (`source`는 출처 번호 목록이며 그림과 표에는 꼭 있어야 한다):

```json
{"type": "text", "text": "문장 [1]"}
{"type": "chart", "kind": "bar", "title": "제목", "unit": "만 대", "rows": [["중국", 1300], ["유럽", 400]], "source": [1]}
{"type": "table", "title": "제목", "head": ["구분", "값"], "rows": [["가", "1"]], "source": [1]}
{"type": "image", "file": "shot.png", "title": "제목", "source": [1], "ai": false}
{"type": "video", "url": "https://...", "title": "제목", "time": "1:20", "source": [1]}
```

- 차트는 `bar`(항목 비교)와 `line`(시간 흐름) 두 가지다. 한 차트에는 한 가지 값만 넣는다. 여러 값을 비교할 때는 차트를 나누거나 표를 쓴다.
- `line`은 간격이 일정한 시점만 넣는다. 빠진 해가 있으면 `bar`를 쓴다.
- 예상치는 이름에 `2026 예상`처럼 적는다.
- `image`의 `file`은 `report.json`이 있는 폴더를 기준으로 적는다. AI 그림이면 `ai`를 true로 하고 `source`는 비워도 된다.
- 연도와 날짜만 있는 문장은 출처 번호가 없어도 통과한다.
