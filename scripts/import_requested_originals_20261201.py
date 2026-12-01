"""Apply the reviewed 道明寺ここあ original MVs (2026-12-01 request); dry-run by default.

Reads migrations/catalog/requested-originals-2026-12-01.json. Fetches each video's metadata once,
checks that it is uploaded by the registered owner channel and that every evidence line is still in
its description, then in ONE transaction:
  * link: sets recordings.official_video_id (only when empty) and optionally adds credits,
  * create: adds a recording with its official video and primary credits.
Videos are created with source_account_id of the owner channel. The description is kept as a
source document. Receipt: catalog_imports + catalog_changes. A second --apply is a no-op.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlalchemy import text
from app.core.config import settings
from app.db.catalog_session import catalog_runtime_session, verify_catalog_identity
from app.integrations.youtube_catalog import YouTubeClient
from app.repositories.youtube_collection import _document

MANIFEST = ROOT / 'migrations/catalog/requested-originals-2026-12-01.json'


def run(apply: bool) -> dict:
    raw = MANIFEST.read_bytes()
    manifest = json.loads(raw)
    videos = {v.id: v for v in asyncio.run(YouTubeClient(settings.youtube_api_key).videos(
        [item['video_id'] for item in manifest['items']]))}
    for item in manifest['items']:
        video = videos.get(item['video_id'])
        if video is None or video.channel_id != manifest['account_channel_id'] or video.availability != 'public':
            raise ValueError('Video unavailable or not from the owner channel: ' + item['video_id'])
        if not all(line in video.description for line in item['evidence']):
            raise ValueError('Evidence changed: ' + item['video_id'])
    changes = []
    with catalog_runtime_session() as s:
        identity = verify_catalog_identity(s)
        s.execute(text('SELECT pg_advisory_xact_lock(731064923)'))
        operation = str(uuid.uuid5(uuid.NAMESPACE_URL, identity + manifest['policy']))
        if s.execute(text('SELECT 1 FROM catalog_imports WHERE operation_id=:op'), {'op': operation}).first():
            return {'already_applied': True}
        account = s.execute(text("""SELECT e.id FROM external_accounts e
            JOIN artist_external_accounts ae ON ae.account_id=e.id AND ae.relationship='owner'
            JOIN artists a ON a.id=ae.artist_id AND a.slug=:slug AND a.archived_at IS NULL
            WHERE e.platform='youtube' AND e.platform_id=:channel AND e.archived_at IS NULL"""),
            {'slug': manifest['artist_slug'], 'channel': manifest['account_channel_id']}).scalar_one()

        def artist(slug):
            return s.execute(text('SELECT id FROM artists WHERE slug=:slug AND archived_at IS NULL'), {'slug': slug}).scalar_one()

        def create(table, sql, params):
            value = dict(s.execute(text(sql), params).mappings().one())
            changes.append((table, 'create', None, value))
            return value

        plan = []
        for item in manifest['items']:
            video = videos[item['video_id']]
            existing = s.execute(text("SELECT * FROM videos WHERE platform='youtube' AND platform_video_id=:id FOR UPDATE"),
                                 {'id': video.id}).mappings().first()
            if existing and (existing['archived_at'] or existing['source_account_id'] not in (None, account)):
                raise ValueError('Existing video conflict: ' + video.id)
            if existing and s.execute(text('SELECT 1 FROM recordings WHERE official_video_id=:id'), {'id': existing['id']}).first():
                raise ValueError('Video already linked: ' + video.id)
            if item['action'] == 'link':
                recording = s.execute(text('SELECT * FROM recordings WHERE id=:id FOR UPDATE'), {'id': item['recording_id']}).mappings().one()
                if recording['archived_at'] or recording['official_video_id'] is not None or recording['title_native'] != item['title']:
                    raise ValueError('Recording changed: ' + str(item['recording_id']))
            plan.append({'video_id': video.id, 'action': item['action'], 'title': item['title'],
                         'recording_id': item.get('recording_id'), 'existing_video': bool(existing)})
            if not apply:
                continue
            if existing:
                video_row = existing
            else:
                video_row = create('videos', """INSERT INTO videos(platform,platform_video_id,source_account_id,title,published_at,
                    duration_seconds,availability) VALUES ('youtube',:external,:account,:title,:published,:duration,:availability)
                    RETURNING *""", {'external': video.id, 'account': account, 'title': video.title,
                                     'published': video.published_at, 'duration': video.duration_seconds,
                                     'availability': video.availability})
            _document(s, video_id=video.id, kind='video_description', external_id=video.id, content=video.description,
                      metadata={'collector': 'reviewed-original-import', 'policy': manifest['policy'],
                                'video': video.model_dump(mode='json'), 'evidence_excerpts': item['evidence'], 'model_calls': 0},
                      disposition='applied', captured_at=datetime.now(UTC))
            if item['action'] == 'link':
                before = dict(s.execute(text('SELECT * FROM recordings WHERE id=:id'), {'id': item['recording_id']}).mappings().one())
                after = dict(s.execute(text('''UPDATE recordings SET official_video_id=:video WHERE id=:id
                    AND official_video_id IS NULL RETURNING *'''), {'video': video_row['id'], 'id': item['recording_id']}).mappings().one())
                changes.append(('recordings', 'update', before, after))
                recording_id = after['id']
                credits = item.get('add_artist_slugs', [])
            else:
                recording_id = create('recordings', '''INSERT INTO recordings(title_native,official_video_id,duration_ms,song_id)
                    VALUES (:title,:video,:duration,:song) RETURNING *''',
                    {'title': item['title'], 'video': video_row['id'], 'song': item.get('song_id'),
                     'duration': video.duration_seconds * 1000 if video.duration_seconds else None})['id']
                credits = item['artist_slugs']
            for slug in credits:
                artist_id = artist(slug)
                if s.execute(text('SELECT 1 FROM recording_artists WHERE recording_id=:r AND artist_id=:a'),
                             {'r': recording_id, 'a': artist_id}).first():
                    continue
                position = s.execute(text('SELECT coalesce(max(position)+1,0) FROM recording_artists WHERE recording_id=:r'),
                                     {'r': recording_id}).scalar_one()
                create('recording_artists', '''INSERT INTO recording_artists(recording_id,artist_id,role,position)
                    VALUES (:r,:a,'primary',:p) RETURNING *''', {'r': recording_id, 'a': artist_id, 'p': position})
        if not apply:
            return {'mode': 'dry-run', 'plan': plan}
        proof = {'policy': manifest['policy'], 'manifest': str(MANIFEST.relative_to(ROOT)),
                 'sources': ['https://www.youtube.com/watch?v=' + item['video_id'] for item in manifest['items']]}
        receipt = s.execute(text('''INSERT INTO catalog_imports(operation_id,catalog_instance_id,manifest_hash,source_kind,
            result_mapping,result_summary) VALUES (:op,:instance,:hash,'manual',CAST(:mapping AS jsonb),CAST(:summary AS jsonb))
            RETURNING id'''), {'op': operation, 'instance': identity, 'hash': hashlib.sha256(raw).hexdigest(),
                               'mapping': json.dumps([{'entity_type': t, 'id': a['id']} for t, _, _, a in changes]),
                               'summary': json.dumps({**proof, 'changes': len(changes)})}).scalar_one()
        for table, action, before, after in changes:
            s.execute(text('''INSERT INTO catalog_changes(import_id,entity_type,entity_id,action,before_data,after_data,provenance)
                VALUES (:receipt,:table,:id,:action,CAST(:before AS jsonb),CAST(:after AS jsonb),CAST(:proof AS jsonb))'''),
                {'receipt': receipt, 'table': table, 'id': after['id'], 'action': action,
                 'before': json.dumps(before, default=str) if before else None,
                 'after': json.dumps(after, default=str), 'proof': json.dumps(proof)})
        return {'mode': 'applied', 'receipt': receipt, 'changes': len(changes), 'plan': plan}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    result = run(args.apply)  # the dry-run path only reads (row locks end with the session)
    print(json.dumps(result, ensure_ascii=False, default=str, indent=1))
