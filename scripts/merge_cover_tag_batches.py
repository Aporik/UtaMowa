"""Validate cover title tagging results and merge them into cover_title_tags.json (no DB access).

Each result line follows specs/019-utawaku-recommend/cover-tagging-guide.md. Result files pair with
their input batch (batch_NN.jsonl -> batch_NN.result.jsonl); video_id order must match. Tag rules
are shared with merge_utawaku_tag_batches.py. Errors stop the merge unless --fix drops bad tags.

  .venv\\Scripts\\python.exe scripts/merge_cover_tag_batches.py outputs/cover-tagging --dry-run
"""
import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.utawaku_recommend import CoverTitleTagCatalog  # noqa: E402
from app.services.utawaku_recommend import COVER_TAGS_FILE  # noqa: E402
from scripts.merge_utawaku_tag_batches import GROUPS, check  # noqa: E402

SOURCE = '테스트용 추정 분류: 곡 마스터에 없거나 태그 없는 곡의 커버 영상을 제목만으로 LLM이 곡을 알아보고 태깅(웹 검색·근거 검수 없음)'


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('folder', type=Path)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--fix', action='store_true', help='drop invalid tags instead of stopping')
    args = parser.parse_args()

    if COVER_TAGS_FILE.exists():
        catalog = json.loads(COVER_TAGS_FILE.read_text(encoding='utf-8'))
    else:
        catalog = dict(source=SOURCE, generated_on=date.today().isoformat(), items=[])
    existing = {item['video_id'] for item in catalog['items']}
    errors, added, counts, not_song, unknown = [], [], Counter(), 0, 0
    for batch in sorted(args.folder.glob('batch_*.jsonl')):
        if batch.name.endswith('.result.jsonl'):
            continue
        result = batch.with_name(batch.stem + '.result.jsonl')
        if not result.exists():
            print(f'skip {batch.name}: no result yet')
            continue
        covers = [json.loads(line) for line in batch.read_text(encoding='utf-8').splitlines() if line.strip()]
        rows = [json.loads(line) for line in result.read_text(encoding='utf-8').splitlines() if line.strip()]
        if [c['video_id'] for c in covers] != [r.get('video_id') for r in rows]:
            errors.append(f'{result.name}: video_id list/order differs from {batch.name}')
            continue
        for cover, row in zip(covers, rows):
            tag_row = {k: v for k, v in row.items() if k in GROUPS}
            tags, problems = check(dict(song_id=0, **tag_row), args.fix)
            extra = set(row) - {'video_id', 'is_song', 'song', 'artist', *GROUPS}
            if extra:
                problems.append(f'unexpected keys {sorted(extra)}')
            if not isinstance(row.get('is_song'), bool):
                problems.append('is_song must be true/false')
            if row.get('is_song') is False and tags:
                problems.append('tags on a non-song video')
                tags = []
            errors += [f'{result.name} {cover["video_id"]}: {p}' for p in problems]
            if cover['video_id'] in existing:
                continue
            is_song = bool(row.get('is_song'))
            added.append(dict(video_id=cover['video_id'], title=cover['title'], is_song=is_song,
                              song=(row.get('song') or None) if is_song else None,
                              artist=(row.get('artist') or None) if is_song else None, tags=tags))
            counts.update(tags)
            not_song += not is_song
            unknown += is_song and not tags
        print(f'{result.name}: {len(rows)} rows')

    for error in errors:
        print(('FIXED ' if args.fix else 'ERROR ') + error)
    if errors and not args.fix:
        sys.exit('Merge stopped; fix the results or rerun with --fix.')
    catalog['items'] += added
    CoverTitleTagCatalog.model_validate(catalog)
    print(f'added {len(added)} covers (not a song {not_song}, song without tags {unknown}), '
          f'list total {len(catalog["items"])}')
    print(counts.most_common())
    if not args.dry_run:
        COVER_TAGS_FILE.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'wrote {COVER_TAGS_FILE}')


if __name__ == '__main__':
    main()
