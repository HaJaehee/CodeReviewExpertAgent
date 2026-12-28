# CREX 홍보영상

92초, 1920×1080, 60fps, 무음. 장면은 `scenes.js` 에 있고, 화면은 시각 `t` 하나로 결정된다.

```bash
node promo/fetch-fonts.js           # 폰트를 npm 에서 받는다 (한 번만, 인터넷 필요)
node promo/render.js                # dist/crex-promo.mp4 + 큐시트 CSV
node promo/render.js --stills 34,57 # 해당 시각의 정지 화면만
```

Playwright(Chromium)와 ffmpeg 가 필요하다. CREX 본체의 의존성이 아니며 반입 번들에도 넣지 않는다.
`promo/` 를 웹 서버로 띄워 `index.html` 을 열면 브라우저에서 재생된다 (스페이스=정지, ←→=1초).

## 소리를 넣을 때

모든 장면 길이가 2초의 배수다. **120BPM** 음악을 0초부터 깔면 컷이 마디에 맞는다.
`dist/crex-promo-cues.csv` 에 효과음 자리와 강조 지점이 초 단위로 있다. 장면을 고치면 다시 만들어진다.

```bash
ffmpeg -i dist/crex-promo.mp4 -i music.wav -c:v copy -c:a aac -b:a 256k -shortest dist/crex-promo-music.mp4
```

## 화면에 나오는 것 가운데 진짜와 예시

| | |
|---|---|
| 진짜 | `enum: [141, 142, 143]`, 라인 주석, 호출 흐름 위험 신호, 중복 기각, 관제 화면. 예제 저장소에 파이프라인을 돌려 나온 값이다 |
| 예시 | 예제 코드, 그리고 두 모델의 답변. `demo/scripted_llm.py` 가 각본대로 답한다 |

성능 수치는 넣지 않았다. CREX 를 실제 모델로 측정한 값이 아직 없다. 관제 화면 캡처에서도
각본 서버의 응답 시간은 지웠다 (`demo/capture.js`).

예제를 다시 만들려면 `demo/make_repo.py <폴더>` 로 저장소를 만들고, `demo/scripted_llm.py <포트> <로그>`
를 띄운 뒤, 그 주소를 적은 `crex.json` 으로 `python -m crex.viz` 를 실행하고 `demo/capture.js <주소>` 를 돌린다.
