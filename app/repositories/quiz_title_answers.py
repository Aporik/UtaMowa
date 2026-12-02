"""Hand-edited title quiz answers (`quiz_title_answers`, revision 010) and their audit receipts."""
from __future__ import annotations

import hashlib
import json
from uuid import uuid4

from sqlalchemy import text

FIELDS = ('clean_title', 'ko_translation', 'ko_reading', 'ko_hanja', 'aliases')


def available(session) -> bool:
    """False before revision 010 is applied; callers then use the resource file only."""
    return session.execute(text("SELECT to_regclass('public.quiz_title_answers') IS NOT NULL")).scalar_one()


def all_rows(session) -> dict[int, dict]:
    rows = session.execute(text(f"SELECT recording_id,{','.join(FIELDS)} FROM quiz_title_answers")).mappings()
    return {r['recording_id']: {f: (list(r[f]) if f == 'aliases' else r[f]) for f in FIELDS} for r in rows}


def lock_recording(session, recording_id: int):
    """Title and song of an active recording, locked for the edit, or None."""
    return session.execute(text("""SELECT id,title_native,song_id FROM recordings
        WHERE id=:id AND archived_at IS NULL FOR UPDATE"""), {'id': recording_id}).mappings().one_or_none()


def recording(session, recording_id: int):
    return session.execute(text("""SELECT id,title_native,song_id FROM recordings
        WHERE id=:id AND archived_at IS NULL"""), {'id': recording_id}).mappings().one_or_none()


def song_recordings(session, song_id: int, recording_ids) -> list[int]:
    """Active recordings of ``song_id`` among ``recording_ids``, lowest first."""
    return list(session.execute(text("""SELECT id FROM recordings WHERE song_id=:song AND id=ANY(:ids)
        AND archived_at IS NULL ORDER BY id"""), {'song': song_id, 'ids': list(recording_ids)}).scalars())


def stored(session, recording_id: int):
    return session.execute(text("""SELECT to_jsonb(q) FROM quiz_title_answers q WHERE recording_id=:id
        FOR UPDATE"""), {'id': recording_id}).scalar_one_or_none()


def save(session, recording_id: int, values: dict, previous: dict | None) -> dict | None:
    """Insert or update the row and write one catalog receipt; None when a concurrent insert won."""
    params = {**values, 'recording': recording_id}
    if previous is None:
        after = session.execute(text("""INSERT INTO quiz_title_answers AS q
            (recording_id,clean_title,ko_translation,ko_reading,ko_hanja,aliases)
            VALUES (:recording,:clean_title,:ko_translation,:ko_reading,:ko_hanja,:aliases)
            ON CONFLICT (recording_id) DO NOTHING RETURNING to_jsonb(q)"""), params).scalar_one_or_none()
        if after is None:
            return None
    else:
        after = session.execute(text("""UPDATE quiz_title_answers q SET clean_title=:clean_title,
            ko_translation=:ko_translation,ko_reading=:ko_reading,ko_hanja=:ko_hanja,aliases=:aliases
            WHERE recording_id=:recording RETURNING to_jsonb(q)"""), params).scalar_one()
    summary = json.dumps({'recording_id': recording_id, 'policy': 'quiz-title-answer-edit-v1'})
    canonical = json.dumps({'recording_id': recording_id, **values}, sort_keys=True, ensure_ascii=False)
    receipt = session.execute(text("""INSERT INTO catalog_imports
        (operation_id,catalog_instance_id,manifest_hash,source_kind,result_mapping,result_summary)
        SELECT :operation,id,:digest,'manual',CAST(:mapping AS jsonb),CAST(:summary AS jsonb)
        FROM catalog_instance RETURNING id"""), {
        'operation': uuid4(), 'digest': hashlib.sha256(canonical.encode()).hexdigest(), 'summary': summary,
        'mapping': json.dumps([{'entity_type': 'quiz_title_answers', 'id': after['id'], 'version': after['version']}]),
    }).scalar_one()
    session.execute(text("""INSERT INTO catalog_changes
        (import_id,entity_type,entity_id,action,before_data,after_data,provenance)
        VALUES (:receipt,'quiz_title_answers',:id,:action,CAST(:before AS jsonb),CAST(:after AS jsonb),
                CAST(:summary AS jsonb))"""), {
        'receipt': receipt, 'id': after['id'], 'action': 'create' if previous is None else 'update',
        'before': None if previous is None else json.dumps(previous), 'after': json.dumps(after), 'summary': summary,
    })
    return after
