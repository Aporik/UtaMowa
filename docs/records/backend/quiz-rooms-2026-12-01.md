# 같이 맞추기(베타) 로컬 검증

2026-12-01 사용자 요청("방으로 들어와서 같이 오리지널 곡 듣고 제목 빠르게 맞추기", 베타)으로 구현했다. 스펙: [020](../../../specs/020-quiz-rooms/spec.md). 운영에는 배포하지 않았다.

## fixture 테스트

- `pytest tests/test_quiz_rooms.py`: 8 passed. 출제(보기 4개·제목 중복 없음·듣기 구간 범위·소속사 범위·같은 가수 우선 보기), 방 진행(방장 권한·두 번째 답 무시·전원 답하면 공개·점수·순위), 입장 규칙(같은 닉네임·정원·없는 방), 재접속 토큰·이전 연결 무시·방장 이전·빈 방 삭제, 잘못된 답·마감 후 공개, 곡 부족 시 로비 복귀, WebSocket 생성·입장·메시지 크기·API 키.
- `npx vitest run`(web): 14 files, 84 passed. `quiz-room.test.ts`(연결 URL·초대 링크, 토큰 저장 후 끊김 재연결 시 같은 토큰으로 `join`, 입장 실패 시 재연결 중단)와 `server.test.ts`의 WebSocket 전달(`/api/quiz/rooms/ws`만 API 키를 붙여 전달, 다른 경로 거부).
- `vue-tsc -b` 통과. 전체 `pytest`의 기존 실패 1건(`test_vocadb_parses_originals_and_credit_roles`)은 이번 변경 전에도 실패한다.

## 실데이터 로컬 확인

- 출제 대상: MV 오리지널 855곡(KAMITSUBAKI 311, RK Music 202, RIOT MUSIC 38, Re:AcT 47). 운영 DB 조회만 했다.
- Vite 프록시(`ws://localhost:5174/api/quiz/rooms/ws`)로 두 참가자가 KAMITSUBAKI 5문제를 끝까지 진행했다. 문제마다 재생 대기 4.0초, 0.5초 뒤 답해 정답 983점, 결과 순위가 점수 순(2,949·1,966점)이었고 한 판에 25초 걸렸다. 같은 가수 곡으로 보기가 채워졌다(예: 美古途 4곡).
- Playwright로 데스크톱(1100px)·휴대폰 폭(390px) 브라우저 두 개를 띄워 방 만들기 → 초대 링크 입장 → 설정 → 문제(화면 가림·남은 시간) → 답 → 정답 공개(고른 사람·점수·영상 노출)를 확인했다. 페이지 오류 0건. 자동 재생 정책을 끈 headless 브라우저라 실제 휴대폰 소리 재생은 확인하지 않았다.

## 로컬 전용 제한(같은 날)

사용자 요청으로 Git에 올리되 운영에서는 보이지 않게 막았다. 웹 탭은 `import.meta.env.DEV`에서만 만들고 방 화면은 지연 로딩이라 `vite build` 결과에 `quiz/rooms` 코드가 없다. `server.mjs`와 백엔드는 `QUIZ_ROOMS_ENABLED=true`일 때만 연다(테스트 `test_rooms_are_closed_unless_enabled`, `server.test.ts`).

## 남은 확인

- 운영 배포 후 `server.mjs`를 거친 WebSocket 연결(Railway 프록시의 유휴 연결 처리 포함, 클라이언트는 20초마다 ping).
- 실제 휴대폰에서 자동 재생 차단 시 `소리 켜고 재생` 버튼 동작과 기기 간 재생 차이.
