"""Export cover videos whose song has no tags into batch files for title-level tagging (DB read-only).

A cover needs title tagging when its title matches no song in the song master, or the matched song
has no tags in utawaku_song_tags.json. Covers already in cover_title_tags.json are skipped.
Output: <out>/batch_NN.jsonl with {"video_id","title"} per line.
Rules: specs/019-utawaku-recommend/cover-tagging-guide.md

  .venv\\Scripts\\python.exe scripts/export_cover_tag_batches.py --out outputs/cover-tagging --size 200
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session  # noqa: E402

from app.db.catalog_session import catalog_engine, catalog_url  # noqa: E402
from app.repositories import utawaku_recommend as repository  # noqa: E402
from app.services.cover_song_match import build_title_index, match_title  # noqa: E402
from app.services.utawaku_recommend import cover_title_tags, tag_catalog  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--size', type=int, default=200, help='covers per batch')
    parser.add_argument('--start', type=int, default=0, help='first batch number')
    args = parser.parse_args()

    _, tag_items = tag_catalog()
    tagged_songs = {sid for sid, (_, tags) in tag_items.items() if tags}
    done = set(cover_title_tags())
    with Session(catalog_engine(catalog_url())) as session:
        rows = repository.cover_rows(session)
        by_title = build_title_index(repository.song_names(session))
    singers, titles = {}, {}
    for row in rows:
        singers.setdefault(row['cover_id'], set()).update(
            n for n in (row['name'], row.get('name_ko'), row.get('name_latin'), *(row.get('aliases') or ()))
            if n and len(n) >= 2)
        titles[row['cover_id']] = (row['video_id'], row['title'])
    pending, seen = [], set()
    for cover_id, (video_id, title) in sorted(titles.items()):
        if video_id in done or video_id in seen:
            continue
        song_id = match_title(title, by_title, exclude=singers[cover_id])
        if song_id not in tagged_songs:
            pending.append(dict(video_id=video_id, title=title))
            seen.add(video_id)

    args.out.mkdir(parents=True, exist_ok=True)
    for index in range(0, len(pending), args.size):
        path = args.out / f'batch_{args.start + index // args.size:02}.jsonl'
        with path.open('w', encoding='utf-8') as file:
            for item in pending[index:index + args.size]:
                file.write(json.dumps(item, ensure_ascii=False) + '\n')
        print(f'{path}: {min(args.size, len(pending) - index)} covers')
    print(f'pending {len(pending)} (already title-tagged {len(done)})')


if __name__ == '__main__':
    main()
