# YouTube Topic 배급 음원 연결

2026-11-29 사용자 요청으로 등록 채널 밖의 `<아티스트> - Topic` 채널에 올라온 공식 배급 음원(`Provided to YouTube by`)을 기존 녹음과 대조해 연결했다. 계기는 幸祜 `Revy`가 미등록 `KOKO - Topic` 채널에만 있던 사례다. 신규 녹음 생성, 수집 활성화, 아티스트 owner 관계 추가는 하지 않았다.

## 판정 기준

- 설명에 `Provided to YouTube by`가 있고 공개 상태인 영상만 대상으로 했다.
- 설명의 `곡명 · 아티스트…` 줄을 읽어 미연결 오리지널 녹음(커버 표시 제외)과 대조했다. 곡명은 NFKC 정규화 후 같아야 하고, `feat.` 유무가 다르면 제외했다. 버전 표기(instrumental·live·remix 등)도 일치해야 한다.
- 크레딧 아티스트 중 하나가 녹음 명의의 이름·별칭과 정확히 일치해야 한다. Topic 채널의 로마자 표기(예: `Leona Shishigami`, `Tsunomaki Watame`)는 채널별로 확인한 대응표만 썼다.
- 재생 길이는 녹음과 3초 이내로 차이 나야 한다. 길이가 없는 녹음은 앨범명 일치를 요구했다.
- 한 녹음에 후보가 여럿이면 앨범명이 일치하는 영상, 그다음 먼저 게시된 영상을 골랐다. 한 영상이 녹음 여러 건에 맞으면 보류했다.
- Topic 채널은 `collection_enabled=false` 외부 계정으로만 저장하고 영상의 `source_account_id`에 연결했다.

## 반영 결과

| 반영 | 녹음 연결 | 생성 영상 | 생성 외부 계정 | 근거 |
| --- | --- | --- | --- | --- |
| `catalog_imports` 11188 | 145 | 145 | 22 | 앞선 세션의 1차 대조(`outputs/topic-2026-11-29/`) |
| `catalog_imports` 11189 | 278 | 278 | 27 | 수집해 둔 Topic·배급사 페이지 ID 전체 재대조(`outputs/topic-full-2026-11-29/`) |
| `catalog_imports` 11190 | 648 | 648 | 4 | 새 API 키로 Topic 채널을 `search.list`로 열거하고 재대조(`outputs/topic-full-2026-11-29/search/`) |

세 반영을 합쳐 녹음 1,071건에 Topic 배급 음원을 연결했다.

### 11190 검색 열거

- 사용자가 YouTube API 키를 새 프로젝트 키로 바꾼 뒤 `search.list`(channelId·type=video·order=date)로 Topic 채널 업로드를 열거했다. 미연결 오리지널이 많은 아티스트 순으로 8,800 units를 사용했다.
- 열거를 마친 채널: NAYUTA·KAF·Haru Saruhi·RIM·Isekaijoucho·VALIS·KOKO·AZKi·Hoshimachi Suisei·HACHI·CIEL(2)·Iori Matsunaga·Maisaki Berry·TamaQuon·Stratia·Tsunomaki Watame·Leona Shishigami·Mea Kagura·Suu Usuwa·Tina·Ruri Enma·白玖ウタノ.
- 채널 검색으로 `KAF - Topic`, `HACHI - Topic`, `Stratia - Topic`, `Maisaki Berry - Topic`, `Mea Kagura - Topic`을 찾았다. 같은 이름의 다른 가수 채널도 함께 열거됐지만, 실제 후보는 모두 해당 아티스트 본인의 Topic 채널에서만 나왔다. `龍ヶ崎リン`은 Topic 채널을 찾지 못했다.
- 검색 ID 2,321개 중 새 ID 1,802개의 상세를 `videos.list`로 받았다. 후보 682건 중 앨범명까지 일치한 것이 607건이고, 재생 길이 차이는 677건이 1초 이내였다. 커버 표기(`-Covers-`, `Utattemita` 등) 34건을 보류하고 648건을 반영했다.
- 운영 DB를 다시 조회해 648건이 모두 연결된 것을 확인했다. 세 반영에서 만든 영상을 녹음 2건 이상이 공유하는 경우는 없다.

- 11189는 앞선 조사에서 상세를 받지 않은 ID 488개(TuneCore 발매 페이지와 웹 조사 ID)를 `videos.list`로 받아 기존 상세 935개와 함께 대조했다. 영상 1,422개 중 배급 음원은 1,183개, 이미 연결된 영상은 160개였다.
- 아티스트별 상위 연결 건수: nayuta 32, CIEL 30, 獅子神レオナ 26, 星街すいせい 22, 角巻わため·AZKi 각 20, 大神ミオ 16, 幸祜 14.
- 幸祜 `Revy`(녹음 8430)는 11188에서 `NTQ8Cj0SRMM`으로 연결됐다.
- 운영 DB를 다시 조회해 11189의 녹음 278건이 모두 해당 영상과 연결된 것을 확인했다. 이번에 만든 영상을 녹음 2건 이상이 공유하는 경우는 없다. 기존 데이터에는 녹음 여러 건이 영상 하나를 공유하는 사례가 55건 있으며, 이번 작업에서는 변경하지 않았다.

## 보류

- 커버 표기 6건: Topic 앨범명이 `SINSEKAI SPECIAL COVER LIVE`, `-Anime Cover-`, `-Covers-`인 녹음(7727·7728·7729·7730·8953·9329). DB에서는 커버로 표시되지 않았지만, 연결하면 오리지널 목록과 월드컵에 노출되므로 보류했다. 목록은 `outputs/topic-full-2026-11-29/held.json`에 있다.
- 영상 하나에 녹음 여러 건이 맞은 5쌍: `Want You!`(9950·10069), `ナンセンス・ワード`(8948·9296), `ブルーモーメント (feat. 松永依織)`(8808·9775), `恋の宅配便 (feat. AZKi)`(9572·9579), `無色夏`(7909·7910). DB의 중복 녹음 정리가 먼저 필요하다. 목록은 `review.json`에 있다.

## 남은 범위

- YouTube Data API에서 Topic 채널의 업로드 재생목록(`UU…`)과 `playlists.list`는 열리지 않는다(2026-11-29 KOKO Topic 등으로 확인). 전체 업로드를 열거하려면 `search.list`(channelId 지정, 페이지당 100 units)를 써야 하는데, 이날은 프로젝트의 `Search Queries per day` 한도가 이미 소진돼 있었다.
- 11190 이후 열거하지 않은 Topic 채널: Inui Toko·Yurushi Nibiiro·Ookami Mio·asu·Machita Chima·ARU·sooda·Miona Sumeragi·muan ibara·Yukino,Nekono·Anko Asakura·MaiR·Yoshika⁂·Yono·NononoNono 등(각각 미연결 오리지널 1~14건).
- 아직 Topic 채널 검색을 하지 않은 아티스트: 佳鏡院·御莉姫·猫 The Sappiness·氷夏至·夢川かなう·硝子宮·美古途·夕凪機·巫てんり·慈·Figaro·水瀬凪·炭酸水·琶舞·陽月るるふ·あかつき るき 등. 이어서 하려면 `outputs/topic-full-2026-11-29/priority.json`과 `search-state.json`부터 재개한다.
- 남은 미연결 녹음은 커버로 표시되지 않았지만 실제로는 커버이거나, Topic 곡명·길이가 다른 별도 버전이거나, YouTube에 배급되지 않은 곡이 섞여 있다.
- 이번 작업은 DB 반영만 했고 코드 변경은 없다. 일일 worker는 등록 owner 채널만 수집하므로 Topic 채널의 신규 배급 음원을 자동으로 연결하지 않는다.
