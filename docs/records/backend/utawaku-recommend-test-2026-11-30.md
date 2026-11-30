# 우타와꾸 아티스트 추천 테스트 (2026-11-30)

사용자 요청으로 만든 **테스트 단계** 기능이다. 스펙(`specs/`)과 현재 계약 문서에는 아직 올리지 않았다.

## 동작

- 화면: `/recommend` (장르로 추천 / 곡으로 추천 탭, 소속사 필터).
- API(조회 전용, `/api` 아래):
  - `GET /recommend/utawaku/options`: 태그 목록·곡 수, 소속사 목록.
  - `GET /recommend/utawaku/songs?q=&tags=&offset=&limit=`: 곡 선택지. 가창 수 내림차순.
  - `GET /recommend/utawaku/artists?song_ids=&tags=&agency=&limit=`: 추천 아티스트. 곡·태그 중 하나 이상 필요(없으면 422).
- 집계 대상: 곡 마스터(`songs`)에 연결된 공개 우타와꾸 가창. 곡 탭과 같은 노출 조건. 식별된 가창 30회 미만 아티스트는 제외.
- 태그 그룹: 장르(애니송·J-POP·보카로), 사운드(밴드·피아노·어쿠스틱·오케스트라·전자음), 스타일(록·메탈·재즈·시티팝/펑크), 에너지(잔잔한·신나는·힘찬·웅장한), 감정(밝은·따뜻한·치유되는·애절한·몽환적인·어두운), 가창(고음·빠른 가사·랩·듀엣). 사운드·스타일 키는 오리지널 곡 장르 태그, 에너지·감정은 분위기 태그(`app/schemas/music_tags.py`)와 같다. 가창은 우타와꾸 전용.
- 장르 점수: 같은 그룹 안은 OR, 그룹끼리는 맞은 그룹 비율(모두 맞으면 1, 둘 중 하나면 0.5)로 곡 가중치를 정하고, 태그된 곡 가창 중 가중 비율을 표본이 적으면 전체 평균 쪽으로 보정(prior 40). 곡 목록 필터는 모든 선택 그룹을 만족하는 곡만 보인다.
- 곡 점수: 선택 곡별 `IDF × log(1+가창 수)` 합을 곡별 최다 가창자 기준으로 정규화. 많은 사람이 부르는 곡은 가중치가 낮다.
- 집계는 프로세스 메모리에 10분 캐시한다. provider·LLM 호출과 DB 변경은 없다.

## 장르 자료

`app/resources/classification/utawaku_song_tags.json` — 가창 수 상위 600곡(식별된 가창의 약 84%)을 LLM 지식으로 태깅한 **추정 자료**다. 웹 근거 확인·사람 검수를 하지 않았으며 `song_id`와 곡명이 모두 일치할 때만 적용한다. 1차 태깅(장르·사운드·잔잔/신나는) 후 같은 날 에너지·감정을 다시 태깅해 잔잔/신나는 값을 교체했다. 분포: jpop 426, upbeat 297, melancholic 273, anime 223, rock 187, bright 154, powerful 122, calm 121, dark 118, warm 113, vocaloid 108, electronic 66, dreamy 51, grand 45, healing 30. 에너지·감정이 모두 빈 곡 22개(모델이 곡을 모름). 이어서 사운드·스타일·가창을 다시 태깅해 록·전자음 값을 교체했다: band 354, rock 194, electronic 155, piano 91, fast_lyrics 78, orchestral 74, high_notes 66, acoustic 43, duet 23(그룹 곡의 파트 분담 포함), funk 16, rap 11, jazz 3, metal 2. 세 그룹이 모두 빈 곡 10개. 오리지널 곡 음악 분류([original-music-tags](../../original-music-tags.md))의 근거 기준과 다르며 섞지 않는다.

## 검증 (2026-11-30)

- fixture 단위 테스트 `tests/test_utawaku_recommend.py` 6 passed(그룹 OR/AND 포함).
- 스펙: [019-utawaku-recommend](../../../specs/019-utawaku-recommend/spec.md). 태깅 지침과 추출·병합 스크립트로 이어서 진행한다.
- 로컬 API에서 실제 DB 읽기 전용 확인: 장르(보카로+잔잔한) 후보 99명 중 상위 결과 반환, 곡 선택 추천 응답 확인.

## 남은 작업

- 태그 검수·근거 확보, 미분류 곡(상위 600 외, 원문만 있는 가창) 처리.
- 곡 점수가 가창 수가 많은 아티스트에 유리한지 사용자 검토.
- 외형 기반 추천 등 확장은 별도 설계.
