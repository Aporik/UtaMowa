"""Merge the title-quiz answer batches into the application resource (2026-12-01).

Input: `data/quiz/title-answers/batches/batch-NN.json` (questions) and `out/batch-NN.json` (answers written
from model knowledge, not reviewed). Output: `app/resources/quiz/original_title_answers.json`, keyed by
`recording_id`. The values are only used to judge chat answers in the rooms; they are not written to
`recordings.title_ko` or song aliases.

Usage: python scripts/build_quiz_title_answers.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/quiz/title-answers'
TARGET = ROOT / 'app/resources/quiz/original_title_answers.json'
SOURCE = 'quiz-title-answers-v1'
# Korean hanja readings of kanji-only titles (透影 -> 투영), written by hand on 2026-12-01.
HANJA = DATA / 'hanja-readings.json'


def main() -> None:
    items: dict[str, dict] = {}
    hanja = json.loads(HANJA.read_text(encoding='utf-8'))['items']
    for batch in sorted((DATA / 'batches').glob('batch-*.json')):
        questions = json.loads(batch.read_text(encoding='utf-8'))
        answers = json.loads((DATA / 'out' / batch.name).read_text(encoding='utf-8'))
        if len(questions) != len(answers):
            raise SystemExit(f'{batch.name}: {len(questions)} questions but {len(answers)} answers')
        for question, answer in zip(questions, answers):
            if question['recording_id'] != answer['recording_id'] or question['title'] != answer['title']:
                raise SystemExit(f'{batch.name}: order differs at recording {question["recording_id"]}')
            if not (answer.get('clean_title') or '').strip() or not (answer.get('ko_reading') or '').strip():
                raise SystemExit(f'{batch.name}: empty clean_title/ko_reading at {answer["recording_id"]}')
            key = str(answer['recording_id'])
            if key in items:
                raise SystemExit(f'duplicate recording_id {key}')
            items[key] = dict(
                title=answer['title'], clean_title=answer['clean_title'].strip(),
                ko_translation=(answer.get('ko_translation') or '').strip() or None,
                ko_reading=answer['ko_reading'].strip(),
                aliases=[a.strip() for a in answer.get('aliases') or [] if a and a.strip()][:4],
                ko_hanja=hanja.get(key))
    if unknown := set(hanja) - set(items):
        raise SystemExit(f'hanja readings for unknown recordings: {sorted(unknown)}')
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(dict(
        source=SOURCE,
        note='검수 전 추정 자료: 같이 맞추기 채팅 정답 판정에만 쓴다. 곡 마스터 title_ko·별칭에는 넣지 않는다.',
        generated_on='2026-12-01',
        items=items,
    ), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'{len(items)} recordings -> {TARGET.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
