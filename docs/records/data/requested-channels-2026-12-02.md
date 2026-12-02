# 요청 9개 채널 등록·수집 (2026-12-02)

사용자가 요청한 9개 채널을 YouTube channels API(`forHandle`/`id`)로 확인해 신규 통합 DB에 등록했다. 마요·치푸루는 영상 링크로 받아 videos API의 업로드 채널로 등록했다(사용자 결정). 등록 전 채널 ID·이름·한국어 이름·별칭으로 기존 아티스트·계정이 없음을 확인했다. [등록 seed](../../../data/seeds/requested_channels_2026_12_02.json)

| 한국어 이름 | 아티스트 | `artists.id` | YouTube 계정 | 공개 업로드 | 우타와꾸 제목 후보 |
| --- | --- | --- | --- | --- | --- |
| 라티오 유리스 | ラティオ・ユィリス | 1048 | 476 | 1,709 | 908 |
| 네모(별명 갈꼬) | ネモ・テルミナス | 1049 | 477 | 566 | 499 |
| 스즈노 | SZNO | 1050 | 478 | 366 | 79 |
| 마요 | 朔栖まよ | 1051 | 479 | 882 | 22 |
| 미란 | 天羽音みらん | 1052 | 480 | 211 | 161 |
| 나기노 마시로 | 凪乃ましろ | 1053 | 481 | 946 | 241 |
| 치푸루 | 木下ちぷる | 1054 | 482 | 328 | 205 |
| 오마루 | 澄音緒まる | 1055 | 483 | 524 | 22 |
| 코타츠 | KOTATSU | 1056 | 484 | 458 | 334 |

- 한국어 이름은 사용자 요청 표기다. 별칭: 네모 `갈꼬`, SZNO `スズノ`, KOTATSU `こたつ`·`はる`.
- 미란은 2026-10-02 요청의 `MiRan Official Channel`(`UCMZc2rSj7MewoEvXNfjxuKg`, 미등록)과 다른 채널이다. 사용자가 `@AmahaneMiran`으로 정정했다.
- 소속은 모두 비웠다. 채널 설명의 자기 소개(치푸루 `しのプロ所属`, 미란 `個人勢`, 오마루 `avex muchoo 所属クリエイター`, SZNO 제작 크레딧)는 seed의 `affiliation_note`에만 둔다.

## 완료한 작업

- `scripts/register_requested_vsingers.py`에 seed의 `aliases` 등록을 추가했다. dry-run에서 9명 모두 `create`, 적용 변경 31건(아티스트·계정·owner 각 9, 별칭 4), 재실행 `no_changes`.
- `set_account_collection.py`로 9개 계정 `collection_enabled=true`(영수증 12560).
- 프로필 이미지 작업 125–133 모두 `succeeded`, `artists.avatar_url` 저장 확인.
- 공개 업로드 전체 목록 9개 채널 모두 `listing_complete=true`(Git 제외 `db-migration/reports/requested-channels-2026-12-02/`).
- 우타와꾸 제목 후보 2,471개를 `request_run=requested-channels-2026-12-02`로 즉시 실행 등록(`--delay-hours 0`)하고 요청 전용 worker를 실행했다.
- 커버 전용 수집 9개 채널 전체 128페이지 완료, 커버 690개 저장(Shorts 포함, 체크포인트 `.tmp/requested-channels-cover-backfill-2026-12-02.json`): 라티오 유리스 302, KOTATSU 196, SZNO 73, 木下ちぷる 44, 天羽音みらん 27, 朔栖まよ 16, 凪乃ましろ 15, 澄音緒まる 12, ネモ・テルミナス 5.

- 사용자 요청으로 2026-12-02 10:4x KST에 이번 요청의 미시도 대기 작업 2,180개만 9개 채널 순환 순서로 `next_attempt_at`을 조정했다(모두 과거 시각이라 지연 없음). 실행 중·재시도·후속 댓글 확인 작업과 다른 요청은 변경하지 않았다. 조정 전 라티오 유리스 약 270개는 채널 순서대로 먼저 처리됐다.
- 2026-12-02 17시경 첫 PC에서 worker를 중지했고, 같은 날 저녁 다른 PC에서 `request-worker.ps1`로 이어서 실행했다(재개 시점: 성공 2,028, 대기 817, 재시도 4, 실패 1).

## 진행 조회

로그(Git 제외): `.tmp/requested-channels-2026-12-02-worker.*.log`, `.tmp/requested-channels-2026-12-02-covers.*.log`

```powershell
.\.venv\Scripts\python.exe scripts/backfill_requested_utawaku.py status --request-run requested-channels-2026-12-02
```

worker는 로컬 PC에서 실행되며 재부팅 후 자동 재개하지 않는다. 대기 작업은 DB에 있으므로 `.venv`와 `.env`(`DATABASE_URL`·`YOUTUBE_API_KEY`·`OPENAI_API_KEY`)를 갖춘 다른 PC에서 [`scripts/request-worker.ps1`](../../../scripts/request-worker.ps1)로 이어서 실행한다. worker는 report·seed 파일 없이 `request_run`만으로 동작한다. 실행 중 중지된 작업은 90초 lease 만료 후 `retry`로 다시 처리된다(2026-12-02 중지·재시작으로 확인). 두 PC가 동시에 실행해도 YouTube 작업은 한 번에 하나만 선점된다.

```powershell
.\scripts\request-worker.ps1                  # 숨김 실행(이미 실행 중이면 건너뜀)
.\scripts\request-worker.ps1 -Action status
.\scripts\request-worker.ps1 -Action stop
```

대기 작업이 없으면 worker는 스스로 종료한다. 댓글이 아직 없는 최근 방송은 수집기 규칙에 따라 나중에 다시 확인하므로 worker가 오래 남을 수 있다.

## 미완료

- 우타와꾸 세트리스트 수집 진행 중. 후보 수는 최종 방송 수가 아니다(수집기가 실제 방송 여부·소유권·댓글을 다시 판정).
- 오리지널 MV 크레딧 검토·등록, Spotify 계정 연결은 하지 않았다.
- 마요(색소폰)·오마루(피아노)의 연주 방송은 수집하지 않는다. 제목 규칙(`SINGING`: 歌枠·歌配信·カラオケ·弾き語り 등)에 `サックス`·`ピアノ`·`演奏`이 없어 후보는 제목에 `歌枠`이 있는 22개씩뿐이다(전체 업로드 882·524, 제목에 `サックス` 705·`ピアノ` 335). 연주를 넣으려면 가창 기록과 구분되는 계약(채널별 연주 표시, 기록의 연주/가창 구분)이 필요해 전역 키워드 추가로 처리하지 않았다.

## 검증 범위

2026-12-02 실데이터: 채널 ID 확인, 등록 dry-run·재실행 무변경, 업로드 전체 목록, 작업 등록 수, 이미지 작업 상태 DB 조회, 로컬 `/api/artists/{id}` 9개 응답. fixture 테스트는 하지 않았다.
