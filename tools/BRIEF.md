# 지구본 탐구실 — 주제 페이지 제작 공통 지침

이 폴더: `C:\Users\오민현\OneDrive\바탕 화면\HAENAEM_AI\결과물\지구본_인터랙션`
대상: 한국 중학생(일부 고1). 교사가 수업에서 화면에 띄우고 학생이 직접 조작하는 자료.
출판사(해냄에듀) 자료라 틀린 숫자 하나가 문제가 된다.

## 반드시 지킬 것
1. **사실은 조사해서 쓴다.** WebSearch / web-fetch로 공신력 있는 출처(NOAA, NASA, USGS, IPCC, UN, World Bank, 기상청, 국립해양조사원, 교과서 수준 자료, 학술 논문)를 확인한다. 근거를 못 찾은 숫자·문장은 쓰지 않거나 화면에 "확인 필요"라고 적는다. 기억만으로 쓴 숫자 금지.
2. 숫자는 가능한 한 **데이터 파일에서 계산**한다(거리, 합계, 순위 등). 하드코딩하면 출처를 코드 주석과 화면 출처 줄에 남긴다.
3. 부풀리는 말("최고의", "반드시") 금지. 논쟁 중인 내용은 `<span class="tag">가설</span>` / `논쟁` / `확인 필요` 태그로 구분.
4. 단순화한 그림·모형이면 화면에 "모식도" 또는 "단순화"라고 밝힌다.
5. 설명 문장은 중학생이 읽을 수 있게 쉬운 말로. 전문 용어는 처음 나올 때 풀어 쓴다.

## 만들 파일
- `topics/<주제>.html` 하나 (아래 틀 사용)
- 데이터가 필요하면 `data/<주제>_*.js` 로 **JS 파일**에 담는다 (`window.DATA_XXX = {...}`). fetch/JSON 불가 — 교사가 파일을 더블클릭(file://)으로 열어도 동작해야 하기 때문. 데이터 파일은 합쳐서 3MB 이하로 줄인다(좌표 소수 1~2자리, 작은 다각형 생략 등).
- 데이터를 받아 가공한 스크립트는 `tools/<주제>_*.py` 로 남긴다 (다시 만들 수 있게). 파이썬에 numpy/PIL/shapely 없음 — 표준 라이브러리만(json, zlib, struct, base64, urllib).
- 내려받은 원본 파일은 `tools/raw/<주제>/` 에 둔다.

## 손대지 말 것
- `assets/globe.js`, `assets/common.css`, `index.html`, `topics/ao.html`, 다른 주제 파일. 엔진에 기능이 더 필요하면 자기 페이지 안에서 G.scene / G.earthGroup 으로 직접 구현하고, 엔진 수정이 꼭 필요하다고 판단되면 보고서에 적는다.
- 이 폴더 밖 파일은 열거나 바꾸지 않는다(웹 조사는 괜찮다).
- 브라우저 창(mcp__Claude_Browser__*)은 쓰지 않는다 — 여러 작업이 동시에 돌고 있어 충돌한다. 화면 확인은 총괄이 한다.
- git 커밋·배포 하지 않는다.

## 틀과 엔진
- 틀: `topics/_template.html` 을 복사해서 시작. 제목 패널(← 처음 화면 링크), 오른쪽 조작판 `#ctrl`, 왼쪽 아래 설명 `#info`, "📘 원리 알아보기" 설명 창(`.modal`, 단계 `.step`, 생각해 보기 `.quiz`, 참고 `.note`)을 유지한다. 북극진동 페이지(`topics/ao.html`)가 완성 예시다.
- 엔진: `assets/globe.js` 를 처음부터 끝까지 읽고 쓴다. 요점:
  - `const G = Globe.create({start:{lat,lon}, clouds, nightLights, dist, spin, ...})`
  - 지구에 붙는 것은 `G.earthGroup` 에 add (지구와 같이 돈다). 좌표 변환 `G.ll2v(lat,lon,r)` (r=1 이 지표). 셰이더에서 경위도는 `lat=degrees(asin(p.y)); lon=degrees(atan(-p.z,p.x))` (p=정규화한 로컬 좌표).
  - 지구 질감 위에 색을 칠하려면: 반지름 1.003~1.02 구에 ShaderMaterial(transparent, depthWrite:false) 또는 2D canvas 를 등장방형(가로=경도 -180→180, 세로=위도 90→-90)으로 그려 CanvasTexture 로 입힌다. SphereGeometry 의 uv 와 위 좌표식이 맞도록 되어 있다(u=0 이 경도 -180).
  - `G.addMarker(lat,lon,{color,size,data})`, `G.addLabel(lat,lon,text,{color,cls:'small'|'big'})` (지구 뒤로 가면 자동으로 숨음), `G.addLine(pts,{gc:true,color})`, `G.addTube(pts,{width,color})`, `G.addGrid()`, `G.pick(event, objs)` → {lat,lon,object}, `G.onHover(fn)`, `G.flyTo(lat,lon,dist?)`, `G.setSpin(bool)`, `G.onFrame((dt,t)=>{})`, `G.setSubsolar(lat,lon)` (태양 직하점 지정 → 낮밤 경계·밤 불빛이 그에 맞게 바뀜; null 이면 화면 고정 햇빛), `G.setNightLights(k)`, `G.distKm(a,b)`, `G.greatCircle(a,b)`.
  - 도시 등 목록 표는 행을 누르면 `G.flyTo` 로 이동하게 한다(`tr.click` 클래스). 지구본 점·이름표·표·작은 지도의 색은 같은 대상이면 같은 색.
- 스크립트 순서: `../assets/three.min.js` → `../assets/textures.js` → `../assets/globe.js` → 데이터 js → 페이지 코드.

## 품질
- 학생 조작 버튼이 충분히 있어야 한다(슬라이더·프리셋·켜고 끄기·시점 이동·재생 등). 각 조작이 무엇을 보여 주는지 설명 패널이 바뀌면 좋다.
- 화면 폭 820px 미만에서도 쓸 수 있게(공통 CSS가 처리하지만 자기 요소도 확인).
- 끝나면 페이지 안의 `<script>` 들을 뽑아 `node --check` 로 문법 확인한다. 데이터 js 도 `node -e "require('vm').runInNewContext(fs.readFileSync(...), {window:{}})"` 식으로 읽히는지 확인한다.

## 보고 (최종 답변, 한국어, 짧게)
1. 만든/받은 파일 목록과 크기
2. 화면에 넣은 사실·숫자와 각 출처 URL
3. "확인 필요"로 남긴 것, 단순화한 부분
4. 총괄이 브라우저에서 꼭 확인할 조작 3~5개
