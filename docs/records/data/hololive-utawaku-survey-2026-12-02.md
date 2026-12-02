# 홀로라이브 현역 멤버 우타와꾸 후보 조사 (2026-12-02)

2026-12-02 15:06:00~15:28:14 KST에 공식 탤런트 목록에서 조사 대상 63명(JP 30명, EN 15명, ID 9명, DEV_IS 9명)의 YouTube 채널 62개를 특정했다. **62개 채널, 63명의 판정을 완료했다. 30개 이상은 33명(33개 채널), 기준 미달은 30명(29개 채널), 미판정은 0명이다.**

## 조사 방법과 사용량

- 공식 프로필이 연결한 YouTube 채널을 `channels.list`의 `id` 또는 `forHandle`로 조회하고 제목과 설명으로 본인 채널을 확인했다. Fuwawa와 Mococo는 두 공식 프로필이 같은 FUWAMOCO 채널을 가리키므로 멤버 2명과 채널 1개로 집계했다. 이 채널의 영상 수는 두 사람의 공동 채널 수치다. [공식 탤런트 목록(일본어)](https://hololive.hololivepro.com/talents/) · [공식 탤런트 목록(영어)](https://hololive.hololivepro.com/en/talents/) · [공식 숍 소속 분류](https://shop.hololivepro.com/pages/talent) · [Advent 공식 데뷔 공지](https://hololive.hololivepro.com/en/news/20230726-01-37/)
- `playlistItems.list`에서 공개 업로드 재생목록을 최신 항목부터 페이지당 최대 50개씩 읽었다. `research()`와 동일하게 영상 ID를 중복 제거하고 다른 소유자의 항목을 제외했다. 제목에 `casefold()`를 적용한 뒤 다음 키워드의 부분 일치를 셌다. `歌枠`, `歌配信`, `カラオケ`, `弾き語り`, `うたわく`, `singing`, `karaoke`, `acoustic`. 30번째 일치에서 채널 판정을 종료했고 재생목록 끝까지 읽은 채널은 실제 일치 수를 기록했다. [기존 판정 함수](../../../scripts/prepare_requested_vsingers.py) · [키워드 정의](../../../app/integrations/youtube_catalog.py)
- 표의 수치는 제목 키워드로 찾은 **후보 영상 수**다. 실제로 저장된 세트리스트 방송 수는 집계에 사용하지 않았다. 키워드가 없는 우타와꾸와 비공개·삭제·미보존 방송은 빠질 수 있고, 키워드가 들어간 다른 형식의 영상은 포함될 수 있다.
- 최근 1년은 2025-12-02 15:06:00~2026-12-02 15:06:00 KST이며 `contentDetails.videoPublishedAt`을 사용했다. `≥N`은 확인한 구간의 하한이다. 30개에서 멈춘 채널은 남은 영상의 공개일을 검증할 수 없어 관측값을 하한으로 표시했다. 공개일을 알 수 없는 후보가 있는 채널도 하한으로 표시했다.
- 이 조사의 요청 수로 환산한 사용량은 **약 1,321 units**다. `channels.list` 62회와 `playlistItems.list` 1,259회를 각 1 unit으로 계산했다. 조사 한도는 1,500 units였고 기존 `YouTubeClient`의 1초 간격을 사용했다. `search.list` 호출은 0회다. 할당량이나 조사 한도로 전체 조사를 중단한 사례는 없었다. [Google API 할당량 표](https://developers.google.com/youtube/data/determine_quota_cost)
- 채널별 원자료와 호출 집계는 Git에서 제외한 `db-migration/reports/hololive-survey-2026-12-02/`에 있다. JSON의 `listed_videos`는 중복과 타 채널 업로드를 제외하고 제목을 확인한 수이고 `playlist_entries_fetched`는 30번째 후보를 찾은 마지막 페이지의 나머지 항목까지 포함한 수다.
- 2026-12-02에 모의 응답으로 30번째 일치에서 멈추는 동작, 중복·타인 업로드 제외, 전체 페이지 조회, `id`·`forHandle` 분기, 1,500 units 상한, 할당량 오류 시 즉시 중단과 부분 결과 보존을 확인했다. 실데이터 검증에서는 채널별 JSON의 후보 제목과 영상 ID를 다시 검사하고 사용량 합계와 보고서 판정을 대조했다.

## 추가 추천 (30+)

| 멤버 | 브랜치 | 채널 ID | 노래 방송 후보 수 | 최근 1년 후보 수 | 판정 |
| --- | --- | --- | ---: | ---: | --- |
| ときのそら | JP 0기생 | `UCp6993wxpyDPHUpavwDFqgg` | 30+ | ≥15 | 추가 추천 |
| ロボ子さん | JP 0기생 | `UCDqI2jOz0weumE8s7paEk6g` | 30+ | ≥30 | 추가 추천 |
| アキ・ローゼンタール | JP 1기생 | `UCFTLzh12_nrtzqBPsTCqenA` | 30+ | ≥2 | 추가 추천 |
| 赤井はあと | JP 1기생 | `UC1CfXB_kRs3C-zaeTG3oGyg` | 30+ | 미확정 (관측 0) | 추가 추천 |
| 白上フブキ / 시라카미 후부키 | JP 1기생·GAMERS | `UCdn5BQ06XqgXoAxIhbqw5Rg` | 30+ | 미확정 (관측 0) | 추가 추천 |
| 夏色まつり | JP 1기생 | `UCQ0UDLQCjY0rmuxCDE38FGg` | 30+ | ≥16 | 추가 추천 |
| 百鬼あやめ / 나키리 아야메 | JP 2기생 | `UC7fk0CB07ly8oSl0aqKkqFg` | 30+ | ≥3 | 추가 추천 |
| さくらみこ / 사쿠라 미코 | JP 0기생 | `UC-hM6YJuNYVAmUWxeIr9FeA` | 30+ | ≥3 | 추가 추천 |
| 猫又おかゆ / 네코마타 오카유 | JP GAMERS | `UCvaTdHTWBGv3MKj3KVqJVCw` | 30+ | ≥4 | 추가 추천 |
| 不知火フレア / 시라누이 후레아 | JP 3기생 | `UCvInZx9h3jC2JzsIzoOebWg` | 30+ | ≥9 | 추가 추천 |
| 白銀ノエル / 시로가네 노엘 | JP 3기생 | `UCdyqAaZDKHXg4Ahi7VENThQ` | 30+ | ≥4 | 추가 추천 |
| 宝鐘マリン / 호쇼 마린 | JP 3기생 | `UCCzUftO8KOVkV4wQG1vkUvg` | 30+ | ≥1 | 추가 추천 |
| 常闇トワ / 토코야미 토와 | JP 4기생 | `UC1uv2Oq6kNxgATlCiez59hw` | 30+ | ≥3 | 추가 추천 |
| 姫森ルーナ | JP 4기생 | `UCa9Y57gfeY0Zro_noHRVrnw` | 30+ | ≥6 | 추가 추천 |
| 桃鈴ねね | JP 5기생 | `UCAWSyEs_Io8MtpY3m-zqILA` | 30+ | ≥7 | 추가 추천 |
| 尾丸ポルカ | JP 5기생 | `UCK9V2B22uJYu3N7eR_BT9QA` | 30+ | ≥10 | 추가 추천 |
| ラプラス・ダークネス / 라플라스 다크니스 | JP 6기생·holoX | `UCENwRMx5Yh42zWpzURebzTw` | 30+ | ≥3 | 추가 추천 |
| 鷹嶺ルイ | JP 6기생·holoX | `UCs9_O1tRPMQTHQ-N_L6FU2g` | 30+ | ≥4 | 추가 추천 |
| 博衣こより / 하쿠이 코요리 | JP 6기생·holoX | `UC6eWCld0KwmyHFbAqK3V-Rw` | 30+ | ≥10 | 추가 추천 |
| 風真いろは / 카자마 이로하 | JP 6기생·holoX | `UC_vMYWcDjmfdpH6r4TTn1MQ` | 30+ | ≥8 | 추가 추천 |
| Airani Iofifteen | ID AREA15 | `UCAoy6rzhSf4ydcYjJw3WoVg` | 30+ | ≥4 | 추가 추천 |
| Kureiji Ollie / 크레이지 올리 | ID holoro | `UCYz_5n-uDuChHtLo7My1HnQ` | 30+ | ≥4 | 추가 추천 |
| Pavolia Reine | ID holoro | `UChgTyjG-pdNvxxhdsXfHQ5Q` | 30+ | ≥2 | 추가 추천 |
| Mori Calliope | EN Myth | `UCL_qhgtOy0dy1Agp8vkySQg` | 30+ | ≥5 | 추가 추천 |
| IRyS | EN Promise | `UC8rcEBzJSleTkf_-agPM20g` | 30+ | ≥6 | 추가 추천 |
| Hakos Baelz / 하코스 벨즈 | EN Promise | `UCgmPnx-EEeOrZSg5Tiw7ZRQ` | 30+ | ≥7 | 추가 추천 |
| 音乃瀬奏 / 오토노세 카나데 | DEV_IS ReGLOSS | `UCWQtYtq9EOB4-I5P-3fh8lA` | 30+ | ≥28 | 추가 추천 |
| 一条莉々華 | DEV_IS ReGLOSS | `UCtyWhCj3AqKh2dXctLkDtng` | 30+ | ≥3 | 추가 추천 |
| 轟はじめ | DEV_IS ReGLOSS | `UC1iA6_NT4mtAcIII6ygrvCw` | 30+ | ≥11 | 추가 추천 |
| 響咲リオナ | DEV_IS FLOW GLOW | `UC9LSiN9hXI55svYEBrrK-tw` | 30+ | ≥30 | 추가 추천 |
| 虎金妃笑虎 | DEV_IS FLOW GLOW | `UCuI_opAVX6qbxZY-a-AxFuQ` | 30+ | ≥17 | 추가 추천 |
| 水宮枢 | DEV_IS FLOW GLOW | `UCjk2nKmHzgH5Xy-C5qYRd5A` | 30+ | ≥14 | 추가 추천 |
| 輪堂千速 | DEV_IS FLOW GLOW | `UCKMWFR6lAstLa7Vbf5dH7ig` | 30+ | ≥13 | 추가 추천 |

## 기준 미달

| 멤버 | 브랜치 | 채널 ID | 노래 방송 후보 수 | 최근 1년 후보 수 | 판정 |
| --- | --- | --- | ---: | ---: | --- |
| 癒月ちょこ | JP 2기생 | `UC1suqwovbL1kzsoaZgFZLKg` | 3 | 0 | 기준 미달 |
| 大空スバル / 오오조라 스바루 | JP 2기생 | `UCvzGlP9oQwU--Y0r9id_jnA` | 4 | 0 | 기준 미달 |
| 戌神ころね / 이누가미 코로네 | JP GAMERS | `UChAnqc_AY5_I3Px5dig3X1Q` | 13 | 2 | 기준 미달 |
| 兎田ぺこら / 우사다 페코라 | JP 3기생 | `UC1DCedRgGHBdm81E1llLhOQ` | 23 | 0 | 기준 미달 |
| 雪花ラミィ | JP 5기생 | `UCFKOVgVbGmX65RxO3EtH3iw` | 1 | 0 | 기준 미달 |
| 獅白ぼたん | JP 5기생 | `UCUKD-uaobj9jiqB-VXt71mA` | 12 | 0 | 기준 미달 |
| Ayunda Risu | ID AREA15 | `UCOyYb1c43VlX9rc_lT6NKQw` | 29 | 4 | 기준 미달 |
| Moona Hoshinova | ID AREA15 | `UCP0BspO_AMEe3aQqqpo89Dg` | 14 | 1 | 기준 미달 |
| Anya Melfissa | ID holoro | `UC727SQYUvx5pDDGQpTICNWg` | 4 | 0 | 기준 미달 |
| Vestia Zeta / 베스티아 제타 | ID holoh3ro | `UCTvHWSfBZgtxE4sILOaurIQ` | 2 | 1 | 기준 미달 |
| Kaela Kovalskia | ID holoh3ro | `UCZLZ8Jjx_RN2CXloOmgTHVg` | 0 | 0 | 기준 미달 |
| Kobo Kanaeru | ID holoh3ro | `UCjLEmnpCNeisMxy134KPwWw` | 15 | 4 | 기준 미달 |
| Takanashi Kiara / 타카나시 키아라 | EN Myth | `UCHsx4Hqa-1ORjQTh9TYDhww` | 27 | 1 | 기준 미달 |
| Ninomae Ina’nis | EN Myth | `UCMwGHR0BTZuLsmjY_NT5Pwg` | 11 | 1 | 기준 미달 |
| Ouro Kronii | EN Promise | `UCmbs8T6MWqUHP1tIQvSgKrg` | 3 | 0 | 기준 미달 |
| Shiori Novella | EN Advent | `UCgnfPPb9JI3e9A4cXHnWbyg` | 1 | 0 | 기준 미달 |
| Koseki Bijou | EN Advent | `UC9p_lqQ0FEDz327Vgf5JwqA` | 5 | 0 | 기준 미달 |
| Nerissa Ravencroft | EN Advent | `UC_sFNM0z0MWm9A6WlKPuMMg` | 6 | 1 | 기준 미달 |
| Fuwawa Abyssgard · Mococo Abyssgard | EN Advent | `UCt9H_RpQzhxzlyBxFqrdHqA` | 18 | 7 | 기준 미달 |
| Elizabeth Rose Bloodflame | EN Justice | `UCW5uhrG1eCBYditmhL0Ykjw` | 8 | 1 | 기준 미달 |
| Gigi Murin | EN Justice | `UCDHABijvPBnJm7F-KlNME3w` | 1 | 0 | 기준 미달 |
| Cecilia Immergreen | EN Justice | `UCvN5h1ShZtc7nly3pezRayg` | 1 | 0 | 기준 미달 |
| Raora Panthera | EN Justice | `UCl69AEx4MdqMZH7Jtsm7Tig` | 1 | 1 | 기준 미달 |
| 儒烏風亭らでん | DEV_IS ReGLOSS | `UCdXAk5MpyLD8594lm_OvtGQ` | 28 | 4 | 기준 미달 |
| 綺々羅々ヴィヴィ | DEV_IS FLOW GLOW | `UCGzTVXqMQHa4AgJVJIVvtDQ` | 27 | 5 | 기준 미달 |
| 熱千めら | JP ASOBI★MAWARI-TAI! | `UC8eitCE9Z6EwUCs-VUi1blg` | 6 | 6 | 기준 미달 |
| 宙科そぴあ | JP ASOBI★MAWARI-TAI! | `UCROQtXcp2loQEmvpe5rhJzQ` | 4 | 4 | 기준 미달 |
| 鈴鳴つづり | JP ASOBI★MAWARI-TAI! | `UCy9mgxB8pn2C4aNK_MPthDQ` | 3 | 3 | 기준 미달 |
| 百灯キョーコ | JP ASOBI★MAWARI-TAI! | `UCSjQDxud2HkAO2DVD3lwxmw` | 2 | 2 | 기준 미달 |

## 실패·미조회

해당 없음.

## 조사 범위와 제외 사유

- 공식 소속 목록의 현역을 기준으로 삼았다. ASOBI★MAWARI-TAI!의 신규 탤런트 4명은 JP에 포함했다. 赤井はあとの 휴식 공지는 소속 종료가 아니므로 공식 현역 목록에 따라 포함했다. [신규 유닛 공식 데뷔 공지](https://hololive.hololivepro.com/news/20260918-01-411/) · [赤井はあと 휴식 공지](https://cover-corp.com/en/news/detail/c2025103101)
- 이미 등록된 4명은 요청에 따라 제외했다. AZKi, 大神ミオ, 星街すいせい, 角巻わため.
- 공식 졸업생 목록의 湊あくあ, 紫咲シオン, 天音かなた, 桐生ココ, がうる・ぐら, 九十九佐命, セレス・ファウナ, 七詩ムメイ, 火威青과 별도 졸업 공지로 확인한 魔乃アロエ를 제외했다. [공식 졸업생 목록](https://hololive.hololivepro.com/talents?gp=alum) · [魔乃アロエ 졸업 공지](https://cover-corp.com/news/detail/2570)
- 공식 목록의 방송 활동 종료 표기에 따라 沙花叉クロヱ, ワトソン・アメリア를 제외했다. 계약이 종료된 夜空メル, 潤羽るしあ, 人見クリス도 제외했다. [방송 활동 종료의 공식 설명](https://note.cover-corp.com/n/ne3a8b7a553c0?hl=en) · [夜空メル 계약 종료](https://cover-corp.com/en/news/detail/20240116) · [潤羽るしあ 계약 종료](https://cover-corp.com/en/news/detail/20220224b) · [人見クリス 계약 종료 보도](https://www.anitrendz.com/news/2024/01/16/cover-corp-announces-termination-of-yozora-mel)
- HOLOSTARS 전체(JP와 EN), 공식 그룹·운영 채널, 클립·Topic 채널을 제외했다. holoAN의 井月みちる, 花園さやか, 風白ゆき는 요청한 4개 브랜치 밖의 아나운서로 제외했다. 春先のどか, 友人A（えーちゃん）는 공식 목록에 퇴직으로 표시된다. [공식 숍 소속 분류](https://shop.hololivepro.com/pages/talent) · [hololive 공식 채널 목록](https://hololive.hololivepro.com/en/about/) · [holoAN 공식 목록](https://hololive.hololivepro.com/en/talents?gp=holoan)
- JP·DEV_IS 멤버는 일본어 원명을, EN·ID 멤버는 공식 영문 활동명을 썼다. 한국어 이름은 행사 주최 측의 출연 안내 또는 공식 라이선스 게임의 한국어판에서 전체 이름이 확인된 경우에 병기했다. [AGF 2022](https://2022.agfkorea.com/stage) · [AGF 2023](https://www.youtube.com/watch?v=CAxzihUTlX4) · [서울팝콘 공식 게스트](https://seoulpopcon.org/guest) · [서울팝콘 보도자료](https://seoulpopcon.org/pr/?bmode=view&idx=18181970) · [일러스타 페스 공지](https://x.com/illustar_fes/status/1754782900640428531) · [Holo's 화투](https://store.playstation.com/ko-kr/concept/10013845) · [Holo's 화투 스바루·오카유 DLC](https://store.playstation.com/ko-kr/product/JP1970-PPSA27991_00-DLC0010000000000/) · [Holo's 화투 라플라스·이로하 DLC](https://store.playstation.com/ko-kr/product/JP1970-PPSA27991_00-DLC0030000000000) · [SEGA 한국어 공지](https://asia.sega.com/SonicFrontiers/kr/switch2/)

YouTube API 조회와 로컬 파일 작성으로 조사했다. DB 변경, 등록, 수집 worker 실행, 커밋, 푸시는 0건이다.
