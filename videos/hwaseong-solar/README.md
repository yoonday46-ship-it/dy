# 화성 공장 태양광 사업제안 영상 (세로 1080×1920, 57초)
- `scene.py` 3D 장면 8개, `ov.html` 자막, `ov.js` 자막 출력, `music.py` 음악·효과음(직접 만든 소리), `build.sh` 합치기
- 준비: 파이썬 3.13 환경 `v`에 `bpy numpy scipy`, 글꼴 `BlackHanSans-Regular.ttf`, `NotoSansKR.ttf`(Google Fonts, OFL)
- 순서: `bash r.sh` → `v/bin/python music.py` → `node ov.js 1,2,3,4,5,6,7,8 1 ov` → `bash build.sh`
- 숫자 출처: `화성_공장_태양광_제안서_A4.pdf` (2027년 1월)
- 목소리: `tts.py F3 1.08`(Supertonic 3, 모델 파일은 `st3` 폴더) → `mix.py` → `mix.wav`를 영상에 붙임. 이용 조건에 따라 AI 목소리 표시를 마지막 화면에 넣음
- 멘트별 톤: `tone.py 1,2,3,4,5,6,7,8`(문구·음색·속도·쉼) → `pick.py`(녹음 고르기) → `tonemix.sh`(높낮이) → `mix.py`(장면별 음악 세기). 위의 tts.py 방식을 대신함
