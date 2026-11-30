# 커버 영상 제목 태깅 지침

곡 마스터(`songs`)에 없는 곡을 커버한 영상, 또는 곡 마스터에 있지만 태그가 없는 곡의 커버 영상을 **영상 제목만 보고** 원곡을 알아낸 뒤 태그를 붙인다. DB는 바꾸지 않고 결과는 `app/resources/classification/cover_title_tags.json`에 들어간다. Claude·Codex 등 어떤 에이전트가 하든 이 지침을 따른다.

**태그 값과 기준은 [곡 태깅 지침](tagging-guide.md)과 똑같다.** 그 문서의 "태그" 절(장르·사운드·스타일·에너지·감정·가창)을 먼저 읽는다. 이 문서는 입력·출력 형식과 커버 제목에서 곡을 알아내는 방법만 다룬다.

## 작업 방법

1. 입력: `outputs/cover-tagging/batch_NN.jsonl` (Git 제외 폴더). 한 줄에 `{"video_id","title"}`.
2. 출력: 같은 폴더의 `batch_NN.result.jsonl`. 입력과 **같은 순서로 한 줄씩**, 줄 수와 `video_id`가 정확히 같아야 한다.
3. 모델의 지식으로 판단한다. 웹 검색·영상 재생·다운로드는 하지 않는다. 다른 파일·DB·코드는 수정하지 않는다.

## 출력 형식

곡 커버인 경우:

```json
{"video_id": "3M4YemC_0QA", "is_song": true, "song": "Sunflower", "artist": "Post Malone, Swae Lee", "genre": ["western"], "sound": ["electronic"], "style": [], "energy": [], "emotion": ["bright", "dreamy"], "vocal": ["duet"]}
```

곡 커버가 아닌 경우(앨범 예고 XFD, 커버 앨범 소개, 잡담·게임 방송, 메들리 전체, 공지):

```json
{"video_id": "abcdefghijk", "is_song": false, "song": null, "artist": null, "genre": [], "sound": [], "style": [], "energy": [], "emotion": [], "vocal": []}
```

## 곡 알아내기

- `song`: 원곡의 원제 표기(일본어 곡은 일본어, 해외 곡은 원어). 제목에 붙은 `(Cover)`, `歌ってみた`, `piano ver.`, `Live`, `+2key` 같은 꾸밈은 뺀다.
- `artist`: 원곡 가수. 제목에 있으면 그대로 쓰고, 없으면 알고 있을 때만 채운다.
- **커버한 VTuber 본인 이름을 원곡 가수로 쓰지 않는다.** `covered by 理芽`, `/ 町田ちま(Cover)`, `【焔魔るり】`의 이름은 커버한 사람이다.
- 같은 곡이면 영상이 달라도 `song`·`artist`를 같은 표기로 쓴다. 이 두 값으로 같은 곡을 묶는다.
- 곡은 알겠지만 태그를 판단할 만큼 모르면 `is_song: true`에 `song`·`artist`만 채우고 태그는 빈 배열로 둔다.
- 곡 자체를 모르겠으면 `is_song: true`, `song`에 제목에서 읽은 곡명, `artist`는 아는 경우만, 태그는 빈 배열.

## 장르 주의

- 해외(영미권 등) 곡은 `western`, K-POP·엔카·동요 등은 `other`(곡 태깅 지침 참고).
- K-POP 그룹의 일본어 곡도 `other`. 일본 아티스트의 영어 제목 곡(HANA, SIRUP, XG 등)은 `jpop`.

## 끝낸 뒤

- 줄 수·`video_id` 순서가 입력과 같은지 확인한다.
- 검증: `.venv\Scripts\python.exe scripts/merge_cover_tag_batches.py outputs/cover-tagging --dry-run`
- `is_song: false` 개수, 곡을 모른 개수, 확신 낮은 태그를 보고한다.
