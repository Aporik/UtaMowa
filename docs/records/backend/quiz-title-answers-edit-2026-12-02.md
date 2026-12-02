# 같이 맞추기 정답 편집 (2026-12-02)

사용자 요청: 같이 맞추기용 제목 정답(번역·독음 등)을 오리지널 곡 가사 옆에 보여 주고 사람들이 고칠 수 있게 한다. 수정 권한은 사용자 결정으로 가사 편집 키 보유자로 한정했다. 요구사항은 [020 FR-015](../../../specs/020-quiz-rooms/spec.md).

## 구현

- DB: migration `010_quiz_title_answers.sql`. 녹음당 1행, 사람이 고친 녹음만 행이 생긴다. 기본 자료 `app/resources/quiz/original_title_answers.json`(855곡, 검수 전)은 그대로 두고 출제 시 편집본이 같은 녹음 항목을 대체한다. 곡 마스터 `title_ko`·곡 별칭과는 분리한다.
- 호환: `SUPPORTED_REVISIONS`에 001–010을 추가했다(001–009도 계속 허용). 010이 없는 DB에서는 조회가 파일 자료로 동작하고 저장만 503이다. `register_requested_vsingers.py`의 개정 검사도 010을 허용한다.
- API: `GET/PUT /api/recordings/{id}/title-answers`. PUT은 가사와 같은 `X-Lyrics-Editor-Key`. 같은 곡의 다른 녹음으로 요청해도 출제에 쓰는 정답 녹음(정답 자료가 있는 녹음 중 최소 ID)을 편집한다. 저장마다 `catalog_imports`/`catalog_changes` 영수증, `version` 충돌 시 409.
- 목록 표시(같은 날 요청): 곡 탐색 오리지널 항목에 `title_translation_ko`·`title_reading_ko`를 추가하고 아티스트 페이지 오리지널 곡 카드의 제목 옆에 표시한다. 로컬 MEDA 페이지에서 9곡 표시를 스크린샷으로 확인했다.
- 화면: 오리지널 곡 가사 패널 아래 `TitleAnswersSection`(보기·수정, 별칭은 줄마다 하나, `검수 전`/`수정됨` 표시). mock 모드 응답 추가.

## 검증 (2026-12-02)

- fixture 테스트: `tests/test_quiz_title_answers.py` 등 관련 21개 통과, DB fixture 22개는 로컬 PostgreSQL 바이너리가 없어 생략(새 통합 테스트 포함). `tests/test_catalog_migration.py`의 개정 목록·표 수를 010 기준으로 갱신했으나 실행되지 않았다.
- 실DB(개발 Neon) rollback 트랜잭션: 010 SQL 적용 → 정답 조회(파일 자료) → 등록(version 1) → 오래된 version 저장 409 → 수정(version 2) → 이력 `create`·`update` → 컬럼 계약 일치를 확인하고 전부 rollback. 이후 표가 없음을 확인했다. 운영 DB에는 010을 적용하지 않았다.
- 로컬 API: 조회 200(파일 자료), 없는 녹음 404, 편집 키 미설정 PUT 503. 웹 `vue-tsc -b` 통과. 브라우저 화면 확인은 010 적용 전이라 저장을 제외하고 보기만 해당한다.

## 운영 적용 (2026-12-02)

- 코드 `6b98188` 배포 후 배포 API가 `/api/recordings/{id}/title-answers`로 응답하는 것을 확인하고 운영 DB에 `scripts/migrate_catalog.py --apply`로 010을 적용했다(`applied_versions: ["010"]`, `verified: true`). 적용 전에 이 PC의 요청 수집 worker를 010을 허용하는 코드로 다시 시작했고, 적용 후에도 작업을 계속 처리했다.
- 적용 후 배포 API 정답 조회·곡 탐색 200, 로컬 PUT이 503 대신 버전 충돌 409를 반환하는 것을 확인했다(저장된 행 없음).
- 배포 웹 프록시(`web/server.mjs`)가 편집 키 쓰기로 가사 PUT만 허용해 정답 PUT이 405로 막히는 것을 발견했다. 허용 경로에 `/api/recordings/{id}/title-answers`를 추가하고 `web/tests/unit/server.test.ts`에 경우를 더했다. 배포 사이트 편집 키(`LYRICS_EDITOR_KEY`)는 사용자가 Railway Variables에 설정했다.

## 남은 일

- 적용 후 배포 환경에서 편집·출제 반영 확인. 파일 자료 855곡의 전체 검수는 별도.
