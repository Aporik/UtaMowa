"""Find "같이 맞추기" quiz clips that the site's embedded YouTube player cannot play, and write them to
app/resources/quiz/unplayable_videos.json, which the room quiz pool leaves out (app/services/quiz_room_pool.py).

Read-only against the catalog DB and YouTube (videos.list part=status,contentDetails, 1 quota unit per 50
videos). A video is unplayable when YouTube does not return it, it is not public, embedding is disallowed,
it is blocked in KR (regionRestriction) or it is age-restricted (embeds cannot play those), the same rules
as scripts/hide_blocked_archive_videos.py. Nothing in the database changes.

    .venv/Scripts/python.exe scripts/check_quiz_room_playback.py            # report only
    .venv/Scripts/python.exe scripts/check_quiz_room_playback.py --write    # also replace the resource file
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import httpx
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings  # noqa: E402
from app.db.catalog_session import catalog_runtime_session  # noqa: E402
from app.repositories import quiz as quiz_repository  # noqa: E402
from app.services import quiz_room_pool as pool  # noqa: E402

API = 'https://www.googleapis.com/youtube/v3/videos'
REGION = 'KR'


def reason(item: dict | None) -> str | None:
    if item is None:
        return 'missing'
    status, details = item.get('status') or {}, item.get('contentDetails') or {}
    if status.get('privacyStatus') != 'public':
        return 'not_public'
    if status.get('embeddable') is False:
        return 'not_embeddable'
    region = details.get('regionRestriction') or {}
    if REGION in region.get('blocked', []) or ('allowed' in region and REGION not in region['allowed']):
        return 'region_blocked_kr'
    if (details.get('contentRating') or {}).get('ytRating') == 'ytAgeRestricted':
        return 'age_restricted'
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--write', action='store_true', help='replace the resource file')
    args = parser.parse_args()
    if not settings.youtube_api_key:
        raise SystemExit('YOUTUBE_API_KEY is not set')

    clips: dict[str, dict] = {}
    with catalog_runtime_session() as session:
        for source in pool.SOURCES:
            if source == 'utawaku':
                continue
            for song in pool.load(session, source, include_unplayable=True):
                clips.setdefault(song.video_id, dict(source=source, title=song.title, artist=song.artist))
        # The utawaku pool picks streams at random on every load, so check every stream that can be picked.
        rows = session.execute(text(f"""SELECT DISTINCT ON (v.platform_video_id) v.platform_video_id,v.title,a.name_native
            {quiz_repository.SINGLE_SINGER} AND {quiz_repository.PLAYABLE} AND p.start_seconds IS NOT NULL
            ORDER BY v.platform_video_id""")).all()
        for video_id, title, artist in rows:
            clips.setdefault(video_id, dict(source='utawaku', title=title, artist=artist))

    ids = sorted(clips)
    blocked: dict[str, dict] = {}
    with httpx.Client(timeout=30) as client:
        for start in range(0, len(ids), 50):
            chunk = ids[start:start + 50]
            response = client.get(API, params=dict(
                part='status,contentDetails', id=','.join(chunk), key=settings.youtube_api_key,
                fields='items(id,status(privacyStatus,embeddable),contentDetails(regionRestriction,contentRating/ytRating))'))
            response.raise_for_status()
            found = {item['id']: item for item in response.json().get('items', [])}
            for video_id in chunk:
                why = reason(found.get(video_id))
                if why:
                    blocked[video_id] = dict(reason=why, **clips[video_id])

    counts = Counter((clips[v]['source'], 'blocked' if v in blocked else 'ok') for v in ids)
    print(json.dumps(dict(checked=len(ids), counts={f'{s}:{k}': n for (s, k), n in sorted(counts.items())},
                          blocked=blocked), ensure_ascii=False, indent=1))
    if args.write:
        data = dict(
            note='Room quiz clips the embedded player cannot play (KR). Written by scripts/check_quiz_room_playback.py.',
            checked_at=datetime.now(timezone.utc).isoformat(timespec='seconds'), region=REGION,
            checked=len(ids), items=dict(sorted(blocked.items())))
        pool.UNPLAYABLE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        print(f'wrote {pool.UNPLAYABLE_FILE}')


if __name__ == '__main__':
    main()
