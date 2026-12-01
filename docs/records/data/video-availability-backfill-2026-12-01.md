# 영상 공개 상태 확인(unknown 해소)

2026-12-01 사용자 요청으로 `videos.availability='unknown'`인 YouTube 영상의 공개 상태를 YouTube API로 확인해 반영했다. 계기는 "누가 불렀게?"가 `public` 영상만 출제해 출제 범위가 좁고 KMNZ·VESPERBELL 멤버가 출제되지 않던 문제다([퀴즈](../../quiz.md)).

## 원인

세트리스트 이관 시 영상은 확인 전 값 `unknown`으로 저장했다([이관 계획](../../plans/setlist-migration-plan.md)). 이후 YouTube 수집기가 다시 읽은 최근 영상만 `privacyStatus`로 갱신됐고, 2022~2026-09 방송 아카이브 5,781개가 `unknown`으로 남았다. 예: HACHI는 혼자 부른 가창 2,625개 중 14개(아카이브 264개 중 4개)만 출제 가능했고, KMNZ(LITA·TINA·NERO)·VESPERBELL(ヨミ·カスカ) 멤버는 모든 개인 방송이 `unknown`이라 0개였다.

## 처리

- 스크립트: [`scripts/backfill_catalog_video_availability.py`](../../../scripts/backfill_catalog_video_availability.py). `--fetch`는 `videos.list(part=status)` 응답을 `db-migration/reports/catalog-video-availability-youtube.json`(Git 제외)에 저장하고, `--apply`는 지금도 `unknown`인 행만 갱신하며 50건 단위로 `catalog_imports`/`catalog_changes` 영수증을 남긴다.
- API 호출 116회(1 unit씩). 응답: public 5,775, unlisted 1, 미반환 5.
- 미반환 5개(`K0DFQPPj2Js`, `TSDbqEEFZ00`, `kx3YNnBFUDc`, `mUmAjEp_X3w`, `z65138fhtm8`)는 비공개·삭제를 API로 구분할 수 없어 `unknown`으로 두었다.
- 멤버십 한정 영상은 API가 `public`으로 반환한다. 대상 제목 중 멤버십 관련 표기는 7개였고 모두 공개 "멤버십 개설 기념" 방송이었다. 멤버십 한정 방송이 섞였는지는 제목 외에는 확인하지 않았다.

## 반영 결과

| 반영 | 갱신 | 비고 |
| --- | --- | --- |
| `catalog_imports` 11238~11353(116건) | 5,776 | `kind=catalog-youtube-availability-v1` |

반영 후 운영 DB 조회: `public` 37,796, `unlisted` 2, `unknown` 5. 스크립트 재실행 시 갱신 대상 0건.

"누가 불렀게?" 출제 대상(공개 영상에서 혼자 부른 가창 20회 이상): 85명 → 98명, 출제 가능 가창 행 71,308 → 121,700. LITA 68·TINA 390·NERO 653·ヨミ 477·カスカ 80개가 새로 출제 대상이 됐다. HONK THE HORN·NUROJUNK 멤버는 가창자가 "그룹 + 멤버"로 기록돼 단독 가창 조건에 걸리는 별도 문제라 이번 반영으로 바뀌지 않았다.

검증 범위: 실데이터(운영 DB 조회). 데이터 반영만 했고 앱 코드는 바꾸지 않았다.

## 후속: 그룹 + 멤버 표기 허용(같은 날)

`app/repositories/quiz.py`의 `SINGLE_SINGER`에서 다른 가창자가 그 사람이 속한 그룹(`artist_group_members`)이면 두 번째 가창자로 세지 않도록 바꿨다. 이 표기의 행은 HONK THE HORN + MOCO 217·+ BAMBI 113, NUROJUNK + SAKUYA 63·+ KAGURA 56개뿐이다(곡 연결·가창자 2명 기준).

- 출제 대상 98명 → 102명(가창 행 121,700 → 122,160). MOCO 217·BAMBI 124·SAKUYA 63·KAGURA 56개.
- 운영 DB에서 `singer_round(difficulty='hard', count=30, agencies=['RK Music'])`로 30문제가 생성되고 네 멤버가 모두 정답으로 나오는 것을 확인했다(실데이터, 조회만).
- `pytest tests/test_quiz.py`: 9 passed(fixture 테스트, SQL 조건 자체는 실데이터 조회로 확인).
