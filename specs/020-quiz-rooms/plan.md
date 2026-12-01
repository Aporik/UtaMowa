# 같이 맞추기 설계

- 출제: `app/services/quiz_room_pool.py`. `load`가 MV 오리지널 목록·영상 길이·명의별 소속사를 10분 캐시하고, `draw`가 문제(영상 ID·듣기 시작점·보기 4개·정답 번호)를 만든다. 순수 함수라 fixture로 검증한다.
- 방: `app/services/quiz_rooms.py`의 `Hub`. 방·참가자·상태(`lobby` → `loading` → `question` ↔ `reveal` → `finished`)를 메모리에 두고, 방마다 `asyncio.Lock`과 타이머 작업 하나(문제 마감, 정답 공개 후 자동 진행)를 쓴다. 상태가 바뀔 때마다 참가자별 스냅샷(`type='room'`)을 보낸다. 스냅샷에는 정답 번호를 공개 전까지 넣지 않는다.
- 연결: `app/api/routers/quiz_rooms.py`. `GET /api/quiz/rooms/pool`(설정 화면 곡 수)과 WebSocket `/api/quiz/rooms/ws`. 첫 메시지로 `create` 또는 `join`, 이후 `settings`·`start`·`answer`·`next`·`ping`. 오류는 `type='error'`의 `code`·한국어 `message`.
- 운영 구성: API는 `python -m app.runtime`의 uvicorn 프로세스 하나라 메모리 방 상태로 충분하다. 프론트 서비스의 `server.mjs`가 `upgrade` 요청 중 `/api/quiz/rooms/ws`만 백엔드로 넘기고 `X-API-Key`를 붙인다. 개발 서버는 Vite 프록시 `ws: true`.
- 프론트: `web/src/composables/useQuizRoom.ts`(연결·재연결 최대 5회·20초 ping·서버 시계 차이 추정·재접속 토큰 sessionStorage), `web/src/components/QuizRoom.vue`(입장·로비·문제·공개·결과), `web/src/components/RoomClipPlayer.vue`(YouTube IFrame API로 `play_at`에 맞춰 seek·재생, 자동 재생이 막히면 버튼 제공). 퀴즈 페이지의 세 번째 탭이며 초대 링크는 `/quiz?view=room&room=코드`.
- 비용: 영상은 각 브라우저가 YouTube에서 직접 받으므로 서버 트래픽은 작은 JSON 메시지뿐이다.
