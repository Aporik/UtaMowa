# 오리지널 월드컵 MV만 선택

2026-11-29 사용자 요청으로 오리지널 곡 월드컵 설정에 "영상 범위"(`전체 (음원 포함)`·`MV만`) 선택을 추가했다. 같은 날 Topic 배급 음원 1,071건을 연결하면서([Topic 연결 기록](../data/youtube-original-topic-2026-11-29.md)) 오리지널 후보에 MV가 아닌 음원 영상이 늘었기 때문이다.

## 구분 기준

- 운영 DB에서 오리지널 녹음에 연결된 영상의 출처를 조회했다. 아티스트 owner 채널(`artist_external_accounts.relationship='owner'`)의 영상이 856개, 소유 아티스트가 없는 Topic 계정의 영상이 1,071개, 출처가 없는 영상이 2개였다.
- `MV만`은 영상 출처 계정에 owner 관계가 있는 곡만 남긴다. 공식 채널에 올라온 lyric video 같은 MV 외 공식 업로드도 포함하며, 출처가 없는 영상은 제외한다.

## 변경

- `GET /api/explore/songs`에 `mv_only`(오리지널 전용, 그 외 422)를 추가했다.
- `GET /api/worldcup/pool-summary`에 `mv_only`(커버와 함께 쓰면 422)를 추가하고 응답에 `mv_only` 필드를 넣었다. 캐시는 종류와 `mv_only` 조합별로 따로 둔다.
- 웹: 오리지널을 고르면 영상 범위 선택이 나타난다. 기본값은 `전체`다. `MV만`이면 요약과 후보 조회에 `mv_only=true`를 보내고, 안내 문구와 판 이름이 `MV가 있는 오리지널 곡`, `오리지널 MV`로 바뀐다.
- 결과 제출, 대진 검증, 랭킹, DB 스키마는 바꾸지 않았다. MV만 고른 판도 같은 오리지널 랭킹에 합산된다.

## 검증 (2026-11-29)

- `pytest tests/test_worldcup.py tests/test_song_explore.py`: 18 passed, 17 skipped(테스트용 PostgreSQL 없음). 새 DB fixture 테스트 `test_original_mv_only_excludes_topic_distribution_audio`는 skipped 17건에 포함된다. 전체 결과는 662 passed, 275 skipped, 1 failed이며, 실패한 1건은 기존 `test_song_catalogs`다.
- `vue-tsc -b` 통과, `vitest` 80 passed(MV 파라미터를 오리지널에만 보내는지 확인하는 테스트 추가).
- 실데이터, 읽기 전용: 운영 DB에서 오리지널 탐색 결과 전체 1,922곡(0.38초), `mv_only` 849곡(0.24초). 요약 기준 KAMITSUBAKI 765곡 → 312곡, ホロライブ 283곡 → 102곡, RK Music 260곡 → 202곡.
- 로컬 브라우저(Edge, 로컬 API·운영 DB): `MV만`으로 바꾸면 KAMITSUBAKI가 765곡(33명)에서 312곡(28명)으로 바뀐다. 커버를 고르면 선택이 숨겨지는 것도 확인했다.
- 운영 배포와 운영 화면 확인은 하지 않았다.
