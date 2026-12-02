# 같이 맞추기 설계

- 출제: `app/services/quiz_room_pool.py`. `load`가 MV 오리지널 목록·영상 길이·명의별 소속사를 10분 캐시하고, `draw`가 문제(영상 ID·듣기 시작점·정규화한 정답 목록·공개용 제목/번역/독음)를 만든다. 정답 목록은 `answer_entry`가 답 자료(`app/resources/quiz/original_title_answers.json`, `scripts/build_quiz_title_answers.py`로 `data/quiz/title-answers/out/`에서 합침)로 만들고, `is_correct`가 `normalize_answer`(NFKC·casefold·문자/숫자만·가타카나→히라가나) 후 완전 일치 또는 5글자 이상 편집 거리 1로 판정한다. 순수 함수라 fixture로 검증한다.
- 방: `app/services/quiz_rooms.py`의 `Hub`. 방·참가자·상태(`lobby` → `loading` → `question` ↔ `reveal` → `finished`)를 메모리에 두고, 방마다 `asyncio.Lock`과 타이머 작업 하나(문제 마감, 정답 공개 후 자동 진행)를 쓴다. 상태가 바뀔 때마다 참가자별 스냅샷(`type='room'`, 최근 채팅 30개 포함)을 보낸다. 정답 목록은 스냅샷에 넣지 않고 공개 때 곡 정보만 보낸다. 일반 채팅은 `type='chat'` 한 줄만 방송하고, 첫 정답은 "OO님 정답!" 줄을 남긴 뒤 바로 공개 스냅샷을 보낸다.
- 연결: `app/api/routers/quiz_rooms.py`. `GET /api/quiz/rooms/pool`(설정 화면 곡 수)과 WebSocket `/api/quiz/rooms/ws`. 첫 메시지로 `create` 또는 `join`, 이후 `settings`·`start`·`chat`·`next`·`ping`. 오류는 `type='error'`의 `code`·한국어 `message`.
- 운영 구성: API는 `python -m app.runtime`의 uvicorn 프로세스 하나라 메모리 방 상태로 충분하다. 프론트 서비스의 `server.mjs`가 `upgrade` 요청 중 `/api/quiz/rooms/ws`만 백엔드로 넘기고 `X-API-Key`를 붙인다. 개발 서버는 Vite 프록시 `ws: true`.
- 프론트: `web/src/composables/useQuizRoom.ts`(연결·재연결 최대 5회·20초 ping·서버 시계 차이 추정·재접속 토큰 sessionStorage), `web/src/components/QuizRoom.vue`(입장·로비·문제·공개·결과, 모든 화면 아래 채팅. 휴대폰에서는 입력창이 하단 메뉴 위에 고정), `web/src/components/RoomClipPlayer.vue`(YouTube IFrame API로 `play_at`에 맞춰 seek·재생, 자동 재생이 막히면 버튼 제공). 퀴즈 페이지의 세 번째 탭이며 초대 링크는 `/quiz?view=room&room=코드`.
- 비용: 영상은 각 브라우저가 YouTube에서 직접 받으므로 서버 트래픽은 작은 JSON 메시지뿐이다.

## 정답 편집(FR-015, 2026-12-02)

- 저장: `quiz_title_answers`(010). 사람이 고친 녹음만 행이 생긴다. 기본 자료는 `app/resources/quiz/original_title_answers.json` 그대로이며 출제 시 `quiz_room_pool.title_answers()`가 파일 위에 편집본을 덮는다(`app/services/quiz_title_answers.py`).
- 배포 순서: `catalog_session.SUPPORTED_REVISIONS`가 009·010을 모두 허용하는 코드를 먼저 배포한 뒤 010을 적용한다. 미적용 DB에서는 조회가 파일 자료로 동작하고 저장만 503이다.
- API: `GET /api/recordings/{id}/title-answers`(읽기 세션), `PUT`(가사와 같은 `X-Lyrics-Editor-Key`). 응답은 정답을 가진 녹음의 ID·제목·`version`(편집 전 null)·`edited`와 다섯 필드.
- 화면: `OriginalLyricsPanel` 아래 `TitleAnswersSection`. 별칭은 줄마다 하나.
