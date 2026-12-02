"""Title quiz (같이 맞추기) answers of one recording: public read and key-protected edit."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routers.lyrics_edit import require_lyrics_editor
from app.core.security import require_api_key
from app.db.catalog_session import CatalogIdentityError, catalog_runtime_session, get_catalog_session
from app.schemas.quiz_title_answer import QuizTitleAnswerEdit, QuizTitleAnswerRead
from app.services import quiz_title_answers as service

router = APIRouter(tags=['quiz-title-answers'], dependencies=[Depends(require_api_key)])
RecordingId = Annotated[int, Path(ge=1, le=2147483647)]


@router.get('/recordings/{recording_id}/title-answers', response_model=QuizTitleAnswerRead)
def read_title_answers(recording_id: RecordingId, response: Response,
                       session: Annotated[Session, Depends(get_catalog_session)]):
    try:
        value = service.read(session, recording_id)
    except service.RecordingNotFound:
        raise HTTPException(404, '녹음을 찾을 수 없습니다.') from None
    response.headers['Cache-Control'] = 'private, no-store'
    return value


@router.put('/recordings/{recording_id}/title-answers', response_model=QuizTitleAnswerRead,
            dependencies=[Depends(require_lyrics_editor)])
def edit_title_answers(recording_id: RecordingId, draft: QuizTitleAnswerEdit, response: Response):
    try:
        with catalog_runtime_session() as session:
            saved = service.save(session, recording_id, draft)
    except service.RecordingNotFound:
        raise HTTPException(404, '녹음을 찾을 수 없습니다.') from None
    except service.AnswerConflict:
        raise HTTPException(409, '정답이 다른 곳에서 변경되었습니다. 최신 내용을 확인해 주세요.') from None
    except service.AnswersUnavailable:
        raise HTTPException(503, '정답 편집을 위한 DB 변경(010)이 아직 적용되지 않았습니다.') from None
    except (SQLAlchemyError, CatalogIdentityError):
        raise HTTPException(503, '정답을 저장할 수 없습니다. 잠시 후 다시 시도해 주세요.') from None
    service.invalidate()
    response.headers['Cache-Control'] = 'private, no-store'
    return saved
