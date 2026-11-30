"""Export utawaku songs that still lack tags into batch files for LLM tagging (DB read-only).

Songs are ranked by identified utawaku performances (same visibility rules as the recommendation
aggregate). Songs already present in the tag list are skipped. Output: <out>/batch_NN.jsonl with
{"song_id","title","artist"} per line. Tagging rules: specs/019-utawaku-recommend/tagging-guide.md

  .venv\\Scripts\\python.exe scripts/export_utawaku_tag_batches.py --out outputs/utawaku-tagging --size 175 --start 3
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.db.catalog_session import catalog_engine, catalog_url  # noqa: E402
from app.repositories.utawaku_recommend import SINGER_SONG_COUNTS_SQL, SONGS_SQL  # noqa: E402
from app.services.utawaku_recommend import TAGS_FILE  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--size', type=int, default=200, help='songs per batch')
    parser.add_argument('--start', type=int, default=0, help='first batch number')
    parser.add_argument('--limit', type=int, default=None, help='max songs to export')
    args = parser.parse_args()

    tagged = {item['song_id'] for item in json.loads(TAGS_FILE.read_text(encoding='utf-8'))['items']}
    with catalog_engine(catalog_url()).connect() as conn:
        counts = {}
        for row in conn.execute(text(SINGER_SONG_COUNTS_SQL)).mappings():
            counts[row['song_id']] = counts.get(row['song_id'], 0) + row['n']
        pending = [sid for sid in sorted(counts, key=lambda sid: (-counts[sid], sid)) if sid not in tagged]
        pending = pending[:args.limit] if args.limit else pending
        info = {row['song_id']: row for row in conn.execute(text(SONGS_SQL), {'ids': pending}).mappings()}

    args.out.mkdir(parents=True, exist_ok=True)
    for index in range(0, len(pending), args.size):
        path = args.out / f'batch_{args.start + index // args.size:02}.jsonl'
        with path.open('w', encoding='utf-8') as file:
            for sid in pending[index:index + args.size]:
                file.write(json.dumps(dict(song_id=sid, title=info[sid]['title'], artist=info[sid]['artist_name']),
                                      ensure_ascii=False) + '\n')
        print(f'{path}: {min(args.size, len(pending) - index)} songs')
    print(f'pending {len(pending)} (already tagged {len(tagged)})')


if __name__ == '__main__':
    main()
