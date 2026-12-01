# 道明寺ここあ 등록·수집 (2026-12-01)

사용자 요청으로 `https://www.youtube.com/@COCOADOMYOJI`를 channels API `forHandle`로 확인해 신규 통합 DB에 등록했다. 채널 ID `UC5Xse6X7vB_nUL5HvEFVo_g`, 제목 `道明寺ここあ / COCOA DOMYOJI`, 채널 설명 `2025年3月6日活動終了`. 등록 전 이름·별칭·채널 ID로 기존 아티스트·계정이 없음을 확인했다. [등록 seed](../../../data/seeds/requested_channels_2026_12_01.json)

| 항목 | 값 |
| --- | --- |
| 아티스트 | `artists.id=1047` `domyoji-cocoa`, 한국어 이름 미입력(실제 표기 미확인) |
| 소속 | RIOT MUSIC(사용자 결정). 사용자 안내로 졸업 멤버이며, `artists`에 소속 종료일이 없어 화면에는 현역처럼 표시된다 |
| YouTube 계정 | `external_accounts.id=474`, owner 연결, `collection_enabled=true` |
| Spotify 계정 | `0jcSThWUVZxdvtvEZO3EX1` owner 연결(영수증 11356). [결정 파일](../../../migrations/catalog/spotify-account-decisions-4.json) |

## 완료한 작업

- 공개 업로드 536개 전체 목록(Git 제외 `db-migration/reports/requested-channels-2026-12-01/`). 우타와꾸 제목 규칙 후보 326개.
- 제목 규칙에 걸리지 않는 노래 방송 10개(`【歌雑】`, `【sing live】`, `#ほっとここあライブ` 3개, 제목에 `歌って`·`歌いながら`·`弾き語ったり` 등)는 수집기가 같은 규칙으로 다시 판정해 `not_eligible`이 되므로 큐에 넣지 않았다. 전역 제목 규칙은 바꾸지 않았다.
- 커버 전용 수집 11페이지 완료, 커버 108개 저장(체크포인트 `.tmp/requested-channels-cover-backfill-2026-12-01.json`). Shorts 표식 확인·조회수·채널 통계 갱신.
- Spotify 수집(`request_run=requested-channels-2026-12-01`, 작업 4개 성공): 싱글 3장의 녹음 6개(Horizon·マジックアワー・ノーオーディエンス·Fall in Sunset과 각 Instrumental). 컴필레이션 `RIOT OF EMOTIONS`의 본인 트랙은 수집 대상이 아니다.
- 오리지널 MV 6개를 설명의 Vocal 크레딧으로 검토해 반영(영수증 11363, 변경 15건, 재실행 `already_applied`). [manifest](../../../migrations/catalog/requested-originals-2026-12-01.json), 도구 `scripts/import_requested_originals_20261201.py`.
  - Spotify 녹음에 MV 연결: Fall in Sunset(10581), Horizon(10577), マジックアワー・ノーオーディエンス(10579).
  - 새 녹음: スターチス, One for Everything - 道明寺ここあ Ver.(곡 2814에 연결).
  - 전원곡 One for Everything MV를 기존 녹음 8693(RIOT OF EMOTIONS 1번 트랙)에 연결하고 道明寺ここあ 크레딧 추가. 芦澤サキ·長瀬有花·凪原涼菜는 카탈로그에 없어 크레딧하지 않았다.
  - 자동 원곡 규칙(`backfill_youtube_originals.py` 감사)은 프리미어 MV를 `not_eligible`로 보아 수동 검토로 대신했다. 새 녹음의 곡(`songs`) 연결은 2026-11-17 등록분과 같이 하지 않았다.
- `register_requested_vsingers.py`가 DB 개정 009(월드컵 제약만 변경)를 허용하도록 개정 검사를 넓혔다.

## 중단: 우타와꾸 세트리스트

작업 326개를 등록하고 요청 전용 worker를 실행했으나, 세트리스트 선택의 OpenAI 호출이 모두 HTTP 401 `invalid_api_key`(`provider_error`)로 실패해 worker를 중단했다. 2026-11-30까지는 같은 경로가 성공했다. 규칙만으로 확정되지 않는 댓글은 모델 판단이 필요해, 처리된 방송 66개 모두 세트리스트 없이 `review_required`로 끝났다(방송 목록 66개는 저장됨).

2026-12-01 상태: 작업 succeeded 66·pending 260, 가창 0개. 따라서 아직 "누가 불렀게?"(혼자 부른 공개 가창 20회 이상)와 우타와꾸 추천(곡이 식별된 가창 30회 이상) 대상이 아니다.

### 재개

1. `.env`의 `OPENAI_API_KEY`를 유효한 키로 교체한다.
2. 남은 작업 실행(로그는 Git 제외 `.tmp/requested-channels-2026-12-01-worker.*.log`):

```powershell
$env:RUNTIME_CUTOVER_ENABLED='true'
$env:AGENT_ENABLED='true'
.\.venv\Scripts\python.exe scripts/backfill_requested_utawaku.py worker --seed data/seeds/requested_channels_2026_12_01.json --reports db-migration/reports/requested-channels-2026-12-01 --request-run requested-channels-2026-12-01
```

3. 키 오류로 끝난 방송 66개는 같은 `request_run`으로는 중복 방지 키 때문에 다시 등록되지 않는다. 새 `request_run` 라벨로 해당 영상만 다시 큐에 넣는다.

### 2026-12-01 재개

사용자가 `OPENAI_API_KEY`를 교체했다. `models.retrieve`로 키를 확인한 뒤:

- `provider_error`로 끝난 66개 영상만 후보로 둔 보고서(`db-migration/reports/requested-channels-2026-12-01-retry/`, Git 제외)로 `request_run=requested-channels-2026-12-01-retry` 작업 66개를 등록했다. 첫 작업 208210에서 모델 호출이 성공했다(해당 방송은 `no_songs`로 재확인 대기).
- 남은 원래 작업 260개와 재시도 작업은 각각 별도 worker로 병렬 실행한다. `no_songs`·`waiting` 방송은 수집기 규칙에 따라 나중에 다시 확인하므로 worker가 오래 남을 수 있다. 재시도 로그는 `.tmp/requested-channels-2026-12-01-retry-worker.*.log`.

```powershell
.\.venv\Scripts\python.exe scripts/backfill_requested_utawaku.py status --request-run requested-channels-2026-12-01
.\.venv\Scripts\python.exe scripts/backfill_requested_utawaku.py status --request-run requested-channels-2026-12-01-retry
```

## 미완료

- (해결) 프로필 이미지: 로컬 실행은 `.env`에 `AWS_ACCESS_KEY_ID`가 없어 `missing_storage_configuration`으로 실패했으나, 작업 123이 2026-12-01 00:45 UTC에 성공했다(로컬 재실행 전이라 저장소 설정이 있는 다른 worker가 처리한 것으로 보인다). 작업 122는 `skipped_existing`. `artists.avatar_url` 512px 파일 HTTP 200 확인.

## 검증 범위

2026-12-01 실데이터: 채널 ID·업로드 전체 목록, 등록 dry-run·재실행 무변경, 커버 전체 순회, Spotify 후보 발매 대조, 오리지널 증거 줄 확인·재실행 `already_applied`, 작업·방송·녹음 건수 DB 조회. API 응답·화면 검증과 fixture 테스트는 하지 않았다.
