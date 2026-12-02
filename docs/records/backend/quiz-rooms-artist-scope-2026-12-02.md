# 같이 맞추기 아티스트별 출제 범위 (2026-12-02)

사용자 요청: "그룹으로만 선택할 수 있는데 그룹에서 아티스트 하나하나 선택 여부도 할 수 있게. 그룹 섞어서, 아티스트 섞어서, 개인 아티스트도 섞을 수 있게". 스펙 [020 FR-016](../../../specs/020-quiz-rooms/spec.md), 작업 T013. 처음에는 로컬 전용 베타로 만들었고, 같은 날 아래와 같이 운영에 공개했다.

## 변경

- 그룹: KAMITSUBAKI·RK Music·RIOT MUSIC·Re:AcT와 `others`(그 밖의 소속사·소속 없음·아티스트 행이 없는 명의). 화면 이름은 `그 외·개인`.
- 방 설정 `artists`(아티스트 ID 목록)를 추가했다. 고른 그룹에 속하거나 고른 아티스트가 부른 곡이면 출제한다.
- `/api/quiz/rooms/pool`이 문제 종류별로 아티스트 목록(정답을 칠 수 있는 제목 수 포함)을 준다.
- 화면: 그룹 칩은 일부만 고르면 점선과 `고른 수/전체 명`으로 표시한다. "아티스트별로 고르기"를 펼치면 그룹 탭과 이름 검색(모든 그룹)으로 아티스트를 고른다. 출제 곡 수 안내는 그룹·아티스트 합으로 계산해 여러 명이 부른 곡은 조금 많게 셀 수 있다(출제는 서버가 정확한 목록으로 한다).

## 검증

- fixture: `pytest tests/test_quiz_rooms.py` 18 passed(그룹·개인·다른 소속사 섞기, 요약의 `others`·아티스트 수, 잘못된 `artists`·그룹 거부, 메시지 상한). `npx vitest run`(web) 16 files passed(`quiz-room-scope.test.ts` 4개: 섞기, 그룹에서 한 명 빼기·다시 합치기, 그룹 칩, 곡 수). `vue-tsc -b` 통과. 전체 실행 중 1회 실패 1건이 있었으나 재실행에서 재현되지 않았다.
- 실데이터(운영 DB 읽기만, 로컬 API): pool 응답 아티스트 수 오리지널 89명(KAMITSUBAKI 17·RK Music 23·RIOT MUSIC 11·Re:AcT 7·그 외 31), 커버 126명, 우타와꾸 119명. 오리지널 `others` 254곡.
- Vite 프록시 WebSocket으로 `agencies=['RIOT MUSIC']`, `artists=[KMNZ(RK Music), 角巻わため(그 외)]` 설정이 방에 반영되고 20문제로 시작했다. 같은 범위로 `draw` 30문제를 뽑아 RIOT MUSIC 멤버·KMNZ·角巻わため 곡만 나온 것을 확인했다.
- 브라우저 화면 조작은 사용자가 로컬에서 확인한다.

## 맞힌 답 즉시 공개·효과음 (같은 날, FR-017·T014)

사용자 요청: "제목 / 부른 사람 / 게시 날짜 맞추는 대로 해당 정답 보여 주고, 모두 맞춰지면 화면 보여 주고, 각각 맞추면 효과음".

- 채팅 방식 문제 화면에 제목·가수·연도 칸을 두고 맞히는 즉시 정답·맞힌 사람·점수를 채운다. 영상 공개 시점(세 가지 모두 또는 시간 종료)은 그대로다.
- 효과음은 Web Audio로 합성한다(파일 없음). 제목은 3음 상승, 가수·연도는 2음, 4지선다 오답은 낮은 2음. 방 상단 스피커 버튼으로 끄고 켠다(`localStorage` `utamowa-room-sound`).
- 검증: `pytest tests/test_quiz_rooms.py` 18 passed(`found` 순서·값·점수, 부분 정답 시 스냅샷 방송), `npx vitest run` 16 files 94 passed, `vue-tsc -b` 통과. 로컬 Edge(Playwright)에서 WebSocket 방장 + 브라우저 참가자로 아티스트를 KMNZ 한 명으로 고정해 `KMNZ`를 입력하자 가수 칸이 `KMNZ · 게스트 +300`으로 채워지고 제목·연도는 `?`로 남았다. 페이지 오류 0건. 소리는 headless라 귀로 확인하지 않았다.

## 베타 해제·운영 공개 (같은 날, T015)

사용자 요청: "베타 풀어서 배포해서 커밋까지". 방 기능을 기본으로 열고(`QUIZ_ROOMS_ENABLED=false`로만 닫음) 웹의 개발 서버 전용 조건과 베타 표시를 없앴다. Railway Variables 변경 없이 코드 배포만으로 열린다.

- 검증(2026-12-02, 로컬): 전체 `pytest` 724 passed·1 failed(기존 실패 `test_vocadb_parses_originals_and_credit_roles`, 이번 변경과 무관), `npx vitest run` 16 files 94 passed, `vue-tsc -b`·`npm run build` 통과(빌드에 `QuizRoom` 청크 포함). 빌드 결과를 `node server.mjs`로 환경 변수 없이 띄워 `/games/room` 200, `/api/quiz/rooms/ws` 업그레이드 101을 확인했다.
- 남은 확인: 배포 후 Railway 프록시를 거친 WebSocket 유휴 연결 유지(클라이언트 20초 ping)와 실제 휴대폰 재생·효과음.
- 방은 API 프로세스 메모리에만 있어 배포·재시작하면 진행 중인 방이 사라진다.
