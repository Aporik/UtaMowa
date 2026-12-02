"""Title quiz answers: the unreviewed resource file plus hand edits stored in `quiz_title_answers`.

An edited row replaces the file entry of the same recording. A song is answered through one recording:
the lowest recording of the song that has answer data (the same rule the quiz pool uses), so the editor
always opens that recording even when it is reached from another recording of the song.
"""
from __future__ import annotations

import logging
import time
from threading import Lock

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.repositories import quiz_title_answers as repository
from app.schemas.quiz_title_answer import QuizTitleAnswerEdit, QuizTitleAnswerRead

logger = logging.getLogger(__name__)
EDITED_TTL_SECONDS = 60
_edited: tuple[float, dict[int, dict]] | None = None
_lock = Lock()


class RecordingNotFound(Exception):
    pass


class AnswerConflict(Exception):
    pass


class AnswersUnavailable(Exception):
    """The database does not have revision 010 yet."""


def _file_answers() -> dict[int, dict]:
    from app.services.quiz_room_pool import file_title_answers
    return file_title_answers()


def edited_answers(now: float | None = None) -> dict[int, dict]:
    """Stored edits, cached briefly; empty when the table is missing or the database is unreachable."""
    global _edited
    now = time.monotonic() if now is None else now
    with _lock:
        if _edited and now - _edited[0] < EDITED_TTL_SECONDS:
            return _edited[1]
    from app.db.catalog_session import CatalogIdentityError, catalog_engine, catalog_url, verify_catalog_identity
    rows: dict[int, dict] = {}
    try:
        url = catalog_url()
        if url:
            with Session(catalog_engine(url), autoflush=False) as session:
                session.execute(text('SET TRANSACTION READ ONLY'))
                verify_catalog_identity(session)
                if repository.available(session):
                    rows = repository.all_rows(session)
                session.rollback()
    except (SQLAlchemyError, CatalogIdentityError):
        logger.warning('Edited quiz title answers are unavailable; using the resource file only')
        return {}
    with _lock:
        _edited = (now, rows)
    return rows


def invalidate() -> None:
    """Forget cached edits and the quiz song lists that resolved answer recordings from them."""
    global _edited
    with _lock:
        _edited = None
    from app.services import quiz_room_pool
    quiz_room_pool.clear_cache()


def merged(file_answers: dict[int, dict], edits: dict[int, dict]) -> dict[int, dict]:
    result = dict(file_answers)
    for recording_id, values in edits.items():
        result[recording_id] = {**values, 'edited': True}
    return result


def answer_recording(session, recording, keys) -> int:
    """The recording that carries the answers of ``recording``'s song."""
    if recording['song_id'] is None:
        return recording['id']
    linked = repository.song_recordings(session, recording['song_id'], set(keys) | {recording['id']})
    return linked[0] if linked else recording['id']


def _edits_in(session) -> dict[int, dict]:
    return repository.all_rows(session) if repository.available(session) else {}


def read(session, recording_id: int) -> QuizTitleAnswerRead:
    found = repository.recording(session, recording_id)
    if found is None:
        raise RecordingNotFound
    edits = _edits_in(session)
    file_answers = _file_answers()
    target = answer_recording(session, found, set(file_answers) | set(edits))
    return _view(session, target, file_answers, edits)


def _view(session, target: int, file_answers, edits) -> QuizTitleAnswerRead:
    title = repository.recording(session, target)['title_native']
    if target in edits:
        version = session.execute(text('SELECT version FROM quiz_title_answers WHERE recording_id=:id'),
                                  {'id': target}).scalar_one()
        return QuizTitleAnswerRead(recording_id=target, title=title, version=version, edited=True, **edits[target])
    base = file_answers.get(target) or {}
    return QuizTitleAnswerRead(recording_id=target, title=title, **{
        f: (base.get(f) or ([] if f == 'aliases' else None)) for f in repository.FIELDS})


def save(session, recording_id: int, draft: QuizTitleAnswerEdit) -> QuizTitleAnswerRead:
    if not repository.available(session):
        raise AnswersUnavailable
    found = repository.recording(session, recording_id)
    if found is None:
        raise RecordingNotFound
    file_answers = _file_answers()
    target = answer_recording(session, found, set(file_answers) | set(_edits_in(session)))
    if repository.lock_recording(session, target) is None:
        raise RecordingNotFound
    previous = repository.stored(session, target)
    if draft.version != (previous['version'] if previous else None):
        raise AnswerConflict
    values = draft.model_dump(exclude={'version'})
    unchanged = previous and all((previous[f] or ([] if f == 'aliases' else None)) == values[f]
                                 for f in repository.FIELDS)
    if not unchanged and repository.save(session, target, values, previous) is None:
        raise AnswerConflict
    session.flush()
    return _view(session, target, file_answers, _edits_in(session))
