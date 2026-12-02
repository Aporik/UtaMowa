import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.main import app
from app.core.config import settings
from app.schemas.quiz_title_answer import QuizTitleAnswerEdit
from app.services import quiz_room_pool, quiz_title_answers
from test_catalog_migration import apply, database, local_server, row


def test_edit_requires_the_editor_key(monkeypatch):
    monkeypatch.setattr(settings, 'api_key', 'read-key')
    monkeypatch.setattr(settings, 'lyrics_editor_key', None)
    with TestClient(app) as client:
        path = '/api/recordings/1/title-answers'
        draft = {'version': None, 'ko_translation': '번역'}
        assert client.put(path, json=draft).status_code == 401
        headers = {'X-API-Key': 'read-key'}
        assert client.put(path, json=draft, headers=headers).status_code == 503
        monkeypatch.setattr(settings, 'lyrics_editor_key', 'edit-key')
        assert client.put(path, json=draft, headers=headers).status_code == 403
        headers['X-Lyrics-Editor-Key'] = 'edit-key'
        assert client.put(path, json=draft | {'aliases': ['x'] * 21}, headers=headers).status_code == 422
        assert client.put(path, json=draft | {'unknown': 1}, headers=headers).status_code == 422


def test_edit_normalizes_text_and_aliases():
    draft = QuizTitleAnswerEdit(version=None, clean_title='  A   title ', ko_reading=' ',
                                aliases=[' 별칭 ', '별칭', '', '다른  별칭'])
    assert draft.clean_title == 'A title' and draft.ko_reading is None
    assert draft.aliases == ['별칭', '다른 별칭']
    with pytest.raises(ValidationError):
        QuizTitleAnswerEdit(version=None, ko_translation='a\x00b')
    with pytest.raises(ValidationError):
        QuizTitleAnswerEdit(version=None, aliases=['가' * 301])


def test_edits_replace_file_entries():
    file_answers = {1: {'ko_translation': '파일'}, 2: {'ko_translation': '그대로'}}
    merged = quiz_title_answers.merged(file_answers, {1: {'ko_translation': '수정', 'aliases': []}})
    assert merged[1] == {'ko_translation': '수정', 'aliases': [], 'edited': True}
    assert merged[2] == {'ko_translation': '그대로'}
    assert file_answers[1] == {'ko_translation': '파일'}


def test_answers_are_edited_on_the_song_answer_recording(database, monkeypatch):
    apply(database)
    info = database.info
    monkeypatch.setattr(settings, 'database_url', f'postgresql://catalog_test@127.0.0.1:{info.port}/{info.dbname}')
    monkeypatch.setattr(settings, 'new_database_instance_id', None)
    monkeypatch.setattr(settings, 'api_key', None)
    monkeypatch.setattr(settings, 'lyrics_editor_key', 'edit-key')
    song = row(database, 'songs', title_native='Fixture song')
    first = row(database, 'recordings', title_native='Fixture song', song_id=song)
    second = row(database, 'recordings', title_native='Fixture song (Live)', song_id=song)
    database.commit()
    base = {first: {'clean_title': 'Fixture song', 'ko_translation': '파일 번역', 'ko_reading': None,
                    'ko_hanja': None, 'aliases': []}}
    monkeypatch.setattr(quiz_room_pool, 'file_title_answers', lambda: base)
    quiz_title_answers.invalidate()

    with TestClient(app, headers={'X-Lyrics-Editor-Key': 'edit-key'}) as client:
        # Reached from another recording of the song, the editor opens the song's answer recording.
        opened = client.get(f'/api/recordings/{second}/title-answers')
        assert opened.status_code == 200, opened.text
        assert opened.json() | {} == {'recording_id': first, 'title': 'Fixture song', 'version': None, 'edited': False,
                                       'clean_title': 'Fixture song', 'ko_translation': '파일 번역',
                                       'ko_reading': None, 'ko_hanja': None, 'aliases': []}
        assert client.get('/api/recordings/999999/title-answers').status_code == 404

        draft = {'version': None, 'clean_title': 'Fixture song', 'ko_translation': '고친 번역',
                 'ko_reading': '픽스처 송', 'aliases': ['픽스처']}
        created = client.put(f'/api/recordings/{second}/title-answers', json=draft)
        assert created.status_code == 200, created.text
        assert created.json()['recording_id'] == first and created.json()['version'] == 1
        assert created.json()['edited'] is True
        assert client.put(f'/api/recordings/{first}/title-answers', json=draft).status_code == 409

        update = draft | {'version': 1, 'aliases': ['픽스처', 'fixture']}
        edited = client.put(f'/api/recordings/{first}/title-answers', json=update)
        assert edited.status_code == 200, edited.text
        assert edited.json()['version'] == 2
        assert client.put(f'/api/recordings/{first}/title-answers', json=update).status_code == 409
        same = client.put(f'/api/recordings/{first}/title-answers', json=update | {'version': 2})
        assert same.json() == edited.json()

    assert quiz_room_pool.title_answers()[first]['ko_translation'] == '고친 번역'
    assert database.execute("""SELECT action,after_data->>'ko_translation' FROM catalog_changes
        WHERE entity_type='quiz_title_answers' ORDER BY id""").fetchall() == [
            ('create', '고친 번역'), ('update', '고친 번역')]
