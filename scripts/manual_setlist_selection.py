"""Fill setlists by hand-reviewed selection instead of the OpenAI comparison call (2026-12-01).

Streams whose model selection failed (transient/provider errors) stay 'unprocessed' with their candidate
comments already stored in source_documents. This tool works on those stored comments only (no YouTube
or OpenAI calls):

  export  [--artist NAME ...] [--skip-artist NAME ...]
                              write review batches of the latest candidate comments (numbered lines)
  export  --sample N          write N streams the model already selected, plus their stored rows as the
                              answer key, to measure review accuracy
  score   --decisions DIR     compare sample decisions with the answer key
  apply   --decisions DIR     validate decisions and store them like the collector does (dry-run unless
                              --apply). One transaction per stream; receipts in catalog_imports/changes.
          --extend            also add songs an earlier run of this tool missed to the setlists it stored
                              (rows unchanged since then only; kept rows keep their ids and are renumbered).

Decision file: JSON list of {"archive_id", "document_id" (null = no setlist), "songs": [{"line",
"end_line"?, "title", "artist"?}]}. Every song must quote its comment line: one timestamp (optionally a
start~end range) on the span, title (and artist when given) copied from it, starts unique and inside the
video. Rows link songs only through confirmed match keys, the same as the collector.
A line with two times where exactly one is bracketed ("(00:15:06) 00:15:20 1. Song" or "02:18:55 (02:19:02)
12. Song") uses the bare time: the bracketed one marks the title call before the song.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlalchemy import text

from app.db.catalog_session import catalog_runtime_session, verify_catalog_identity
from app.integrations.youtube_catalog import find_timestamps, timestamp_seconds
from app.repositories import song_match_keys
from app.repositories.youtube_collection import OWNER_ATTRIBUTION_POLICY

POLICY = 'manual-setlist-selection-v1'
MAX_SPAN = 4
BATCH = 25
FAILED = ('transient_error', 'provider_error')


def latest_candidates(session, archive_id):
    """Latest stored candidate comment per rank for the archive."""
    rows = session.execute(text("""SELECT DISTINCT ON (d.source_metadata->'candidate'->>'rank')
            d.id,d.content_text,d.source_metadata->'candidate'->>'rank' rk
        FROM archive_sources a JOIN source_documents d ON d.id=a.document_id
        WHERE a.archive_id=:a AND a.role='setlist_evidence' AND d.source_kind='youtube_comment'
        ORDER BY d.source_metadata->'candidate'->>'rank',d.captured_at DESC,d.id DESC"""), {'a': archive_id}).all()
    return [dict(document_id=r.id, rank=int(r.rk or 9),
                 lines=[[n, line] for n, line in enumerate((r.content_text or '').splitlines(), 1)])
            for r in sorted(rows, key=lambda r: int(r.rk or 9))]


def stream(session, row):
    return dict(archive_id=row.id, video_id=row.platform_video_id, title=row.title,
                duration_seconds=row.duration_seconds, candidates=latest_candidates(session, row.id))


def write_batches(out: Path, items):
    out.mkdir(parents=True, exist_ok=True)
    for index in range(0, len(items), BATCH):
        (out / f'batch-{index // BATCH + 1:03}.json').write_text(
            json.dumps(items[index:index + BATCH], ensure_ascii=False, indent=1), encoding='utf-8')


def export(args):
    with catalog_runtime_session() as s:
        if args.sample:
            rows = s.execute(text("""SELECT l.id,v.platform_video_id,v.title,v.duration_seconds FROM live_archives l
                JOIN videos v ON v.id=l.video_id
                WHERE l.archived_at IS NULL AND l.setlist_state='partial'
                  AND EXISTS(SELECT 1 FROM performances p JOIN source_documents d ON d.id=p.source_document_id
                             WHERE p.archive_id=l.id AND d.source_metadata->'selection'->>'method'='model'
                               AND d.source_metadata->'selection'->>'status'='selected')
                ORDER BY md5(l.id::text) LIMIT :n"""), {'n': args.sample}).all()
            items = [stream(s, r) for r in rows]
            answers = {str(r.id): [dict(start=p.start_seconds, title=p.raw_title, document_id=p.source_document_id)
                                   for p in s.execute(text("""SELECT start_seconds,raw_title,source_document_id
                                       FROM performances WHERE archive_id=:a AND archived_at IS NULL ORDER BY ordinal"""),
                                                      {'a': r.id})] for r in rows}
            out = Path(args.out)
            write_batches(out / 'batches', items)
            (out / 'answers.json').write_text(json.dumps(answers, ensure_ascii=False, indent=1), encoding='utf-8')
        else:
            rows = s.execute(text("""SELECT l.id,v.platform_video_id,v.title,v.duration_seconds FROM live_archives l
                JOIN videos v ON v.id=l.video_id JOIN artists a ON a.id=l.primary_artist_id
                WHERE l.archived_at IS NULL AND l.setlist_state='unprocessed'
                  AND (cardinality(CAST(:names AS text[]))=0 OR a.name_native=ANY(:names))
                  AND NOT (a.name_native=ANY(:skip))
                  AND NOT EXISTS(SELECT 1 FROM performances p WHERE p.archive_id=l.id)
                  AND (SELECT d.source_metadata->'selection'->>'status' FROM archive_sources src
                       JOIN source_documents d ON d.id=src.document_id
                       WHERE src.archive_id=l.id ORDER BY d.captured_at DESC,d.id DESC LIMIT 1) = ANY(:failed)
                ORDER BY a.name_native,l.broadcast_at"""),
                {'names': args.artist, 'skip': args.skip_artist, 'failed': list(FAILED)}).all()
            items = [stream(s, r) for r in rows]
            write_batches(Path(args.out) / 'batches', items)
    print(json.dumps(dict(streams=len(items), batches=(len(items) + BATCH - 1) // BATCH,
                          candidate_lines=sum(len(c['lines']) for i in items for c in i['candidates']))))


def load_decisions(folder: Path):
    decisions = {}
    for path in sorted(folder.glob('*.json')):
        for item in json.loads(path.read_text(encoding='utf-8')):
            if item['archive_id'] in decisions:
                raise ValueError(f'Duplicate decision: {item["archive_id"]}')
            decisions[item['archive_id']] = item
    return decisions


def paren_pair(line, matches):
    """The bare match when exactly one of two adjacent times is bracketed: "(t1) t2" or "t1 (t2)"."""
    def bracketed(m):
        return m.start() > 0 and line[m.start() - 1] in '(（' and line[m.end():m.end() + 1] in (')', '）')
    first, second = matches
    between = line[first.end():second.start()]
    if bracketed(first) and not bracketed(second) and re.fullmatch(r'[)）]\s+', between):
        return second
    if bracketed(second) and not bracketed(first) and re.fullmatch(r'\s+[(（]', between):
        return first
    return None


def verify(decision, candidates, duration):
    """Rows like the collector's verified_rows, or ValueError."""
    if decision.get('document_id') is None:
        if decision.get('songs'):
            raise ValueError('Songs without a document')
        return []
    candidate = next((c for c in candidates if c['document_id'] == decision['document_id']), None)
    if candidate is None:
        raise ValueError('Unknown document')
    lines = dict((n, line) for n, line in candidate['lines'])
    rows, seen, used = [], set(), set()
    for song in decision['songs']:
        start, end = song['line'], song.get('end_line') or song['line']
        if not start <= end < start + MAX_SPAN or any(n not in lines for n in range(start, end + 1)):
            raise ValueError(f'Invalid span at line {start}')
        span = [lines[n] for n in range(start, end + 1)]
        stamps = [(i, m) for i, line in enumerate(span) if (m := find_timestamps(line))]
        if len(stamps) != 1 or not 1 <= len(stamps[0][1]) <= 2:
            raise ValueError(f'Ambiguous timestamps at line {start}')
        index, matches = stamps[0]
        if len(matches) == 2 and (bare := paren_pair(span[index], matches)) is not None:
            # "(00:15:06) 00:15:20 1. Song": the bracketed time is the title call, the bare one the vocal start.
            matches = [bare]
        elif len(matches) == 2:
            separator = span[index][matches[0].end():matches[1].start()]
            if not re.fullmatch(r'\s*[~〜～–—−-]\s*', separator) or \
                    timestamp_seconds(matches[1].group(1)) <= timestamp_seconds(matches[0].group(1)):
                raise ValueError(f'Invalid range at line {start}')
        title = (song.get('title') or '').strip()
        artist = (song.get('artist') or '').strip() or None
        if not title or not any(title in line for line in span) or (artist and not any(artist in line for line in span)):
            raise ValueError(f'Title/artist not on line {start}')
        seconds = timestamp_seconds(matches[0].group(1))
        if seconds in seen or (duration is not None and seconds >= duration):
            raise ValueError(f'Invalid start at line {start}')
        if set(range(start, end + 1)) & used:
            raise ValueError(f'Overlapping lines at {start}')
        seen.add(seconds)
        used.update(range(start, end + 1))
        rows.append(dict(timestamp=matches[0].group(1), start_seconds=seconds, title=title, original_artist=artist,
                         line_number=start, end_line_number=end))
    return sorted(rows, key=lambda r: r['start_seconds'])


def norm(value):
    return re.sub(r'[\s\W_]+', '', (value or '').lower())


def score(args):
    folder = Path(args.decisions)
    answers = json.loads((folder.parent / 'answers.json').read_text(encoding='utf-8'))
    decisions = load_decisions(folder)
    streams = {item['archive_id']: item for path in sorted((folder.parent / 'batches').glob('*.json'))
               for item in json.loads(path.read_text(encoding='utf-8'))}
    tp = fp = fn = title_ok = same_doc = rejected = 0
    misses = []
    for archive_id, expected in answers.items():
        decision = decisions.get(int(archive_id), dict(document_id=None, songs=[]))
        stream = streams[int(archive_id)]
        try:
            rows = verify(decision, stream['candidates'], stream['duration_seconds'])
        except ValueError as exc:
            rejected += 1
            misses.append((archive_id, 'rejected', str(exc)))
            rows = []
        got = {row['start_seconds']: row['title'] for row in rows}
        exp = {e['start']: e['title'] for e in expected}
        same_doc += bool(expected) and decision.get('document_id') == expected[0]['document_id']
        for start, title in exp.items():
            if start in got:
                tp += 1
                title_ok += norm(got[start]) == norm(title)
            else:
                fn += 1
                misses.append((archive_id, 'missing', start, title))
        for start, title in got.items():
            if start not in exp:
                fp += 1
                misses.append((archive_id, 'extra', start, title))
    print(json.dumps(dict(streams=len(answers), rejected=rejected, same_comment=same_doc, expected_rows=tp + fn, matched_rows=tp,
                          extra_rows=fp, missing_rows=fn, recall=round(tp / max(1, tp + fn), 3),
                          precision=round(tp / max(1, tp + fp), 3), title_exact=round(title_ok / max(1, tp), 3)),
                     ensure_ascii=False))
    for miss in misses[:40]:
        print(json.dumps(miss, ensure_ascii=False))


def check(args):
    """Validate one decision file against its batch without the database."""
    streams = {item['archive_id']: item for item in json.loads(Path(args.batch).read_text(encoding='utf-8'))}
    decisions = json.loads(Path(args.decision).read_text(encoding='utf-8'))
    errors, rows = [], 0
    missing = set(streams) - {d['archive_id'] for d in decisions}
    for decision in decisions:
        stream = streams.get(decision['archive_id'])
        if stream is None:
            errors.append((decision['archive_id'], 'not in batch'))
            continue
        try:
            rows += len(verify(decision, stream['candidates'], stream['duration_seconds']))
        except ValueError as exc:
            errors.append((decision['archive_id'], str(exc)))
    print(json.dumps(dict(decisions=len(decisions), missing=sorted(missing), rows=rows, errors=errors), ensure_ascii=False))


def extend(s, identity, archive, decision, write):
    """Add the songs an earlier manual decision missed to a setlist it stored (2026-12-01 bracketed-time rule).

    Only for setlists stored by this tool and left untouched since: every existing row must still be the
    same row on the same comment and start, so kept rows (ids, credits, links) survive and are renumbered.
    Returns the number of rows added (0 when already extended or nothing is missing).
    """
    archive_id = archive.id
    if s.execute(text("""SELECT 1 FROM catalog_imports WHERE result_summary->>'kind'=:p
            AND (result_summary->>'archive_id')::int=:a"""), {'p': POLICY + ':extend', 'a': archive_id}).first():
        return 0
    receipt = s.execute(text("""SELECT i.id FROM catalog_imports i WHERE i.result_summary->>'kind'=:p
        AND (i.result_summary->>'archive_id')::int=:a"""), {'p': POLICY, 'a': archive_id}).scalar_one_or_none()
    if receipt is None:
        raise ValueError('Setlist not stored by this tool')
    stored = {r.entity_id: r.after_data for r in s.execute(text("""SELECT entity_id,after_data FROM catalog_changes
        WHERE import_id=:r AND entity_type='performances' AND action='create'"""), {'r': receipt})}
    existing = s.execute(text("""SELECT id,ordinal,start_seconds,raw_title,source_document_id,song_id,archived_at,
        to_jsonb(performances) data FROM performances WHERE archive_id=:a ORDER BY ordinal FOR UPDATE"""),
        {'a': archive_id}).all()
    if {p.id for p in existing} != set(stored) or any(p.archived_at is not None for p in existing):
        raise ValueError('Setlist rows changed since the manual import')
    for p in existing:
        before = stored[p.id]
        if (p.start_seconds, p.raw_title, p.source_document_id, p.song_id) != (
                before['start_seconds'], before['raw_title'], before['source_document_id'], before['song_id']):
            raise ValueError(f'Row {p.id} edited since the manual import')
        if p.source_document_id != decision['document_id']:
            raise ValueError('Decision uses a different comment')
    rows = verify(decision, latest_candidates(s, archive_id), archive.duration_seconds)
    starts = {r['start_seconds']: r for r in rows}
    if any(p.start_seconds not in starts or starts[p.start_seconds]['title'] != p.raw_title for p in existing):
        raise ValueError('Stored rows are not part of the new setlist')
    kept = {p.start_seconds: p for p in existing}
    new = [r for r in rows if r['start_seconds'] not in kept]
    if not new or not write:
        return len(new)
    s.execute(text('SET CONSTRAINTS ALL DEFERRED'))
    changes = []
    songs = song_match_keys.link_song_ids(s, [(r['title'], r['original_artist']) for r in new])
    song_of = {r['start_seconds']: song for r, song in zip(new, songs, strict=True)}
    entries = []
    for ordinal, row in enumerate(rows, 1):
        if row['start_seconds'] in kept:
            p = kept[row['start_seconds']]
            after = s.execute(text('''UPDATE performances SET ordinal=:o WHERE id=:id
                RETURNING to_jsonb(performances)'''), {'o': ordinal, 'id': p.id}).scalar_one()
            if p.ordinal != ordinal:
                changes.append(('performances', p.id, 'update', after, p.data))
        else:
            entries.append(dict(ordinal=ordinal, seconds=row['start_seconds'], title=row['title'],
                                artist=row['original_artist'], stamp=row['timestamp'], song=song_of[row['start_seconds']]))
    performances = s.execute(text('''INSERT INTO performances(archive_id,ordinal,start_seconds,raw_title,raw_artist,
            raw_timestamp,source_document_id,song_id)
        SELECT :archive,x.ordinal,x.seconds,x.title,x.artist,x.stamp,:document,x.song
        FROM jsonb_to_recordset(CAST(:entries AS jsonb))
          x(ordinal integer,seconds integer,title text,artist text,stamp text,song integer)
        ORDER BY x.ordinal RETURNING id,to_jsonb(performances) data'''),
        dict(archive=archive_id, document=decision['document_id'], entries=json.dumps(entries, ensure_ascii=False))).all()
    if len(performances) != len(entries):
        raise RuntimeError(f'Performance insert count mismatch: {archive_id}')
    changes += [('performances', p.id, 'create', p.data, None) for p in performances]
    # Same singer as the kept rows (the owner credit the first import recorded).
    singers = s.execute(text('''SELECT DISTINCT artist_id FROM performance_artists
        WHERE performance_id=ANY(CAST(:ids AS integer[]))'''), {'ids': list(kept_ids := [p.id for p in existing])}).scalars().all()
    if len(singers) == 1:
        credits = s.execute(text('''INSERT INTO performance_artists(performance_id,artist_id,role,position)
            SELECT p,:a,'lead',0 FROM unnest(CAST(:ids AS integer[])) p RETURNING id,to_jsonb(performance_artists) data'''),
            dict(a=singers[0], ids=[p.id for p in performances])).all()
        changes += [('performance_artists', c.id, 'create', c.data, None) for c in credits]
    body = dict(policy=POLICY, action='extend', archive_id=archive_id, decision=decision, kept=kept_ids)
    raw = json.dumps(body, sort_keys=True, ensure_ascii=False)
    new_receipt = s.execute(text('''INSERT INTO catalog_imports(operation_id,catalog_instance_id,manifest_hash,source_kind,
        result_mapping,result_summary) VALUES (:op,:instance,:hash,'manual',CAST(:mapping AS jsonb),CAST(:summary AS jsonb))
        RETURNING id'''), dict(op=str(uuid.uuid5(uuid.NAMESPACE_URL, f'{identity}:{POLICY}:extend:{archive_id}')),
            instance=identity, hash=hashlib.sha256(raw.encode()).hexdigest(),
            mapping=json.dumps([dict(entity_type=t, id=i) for t, i, _, _, _ in changes]),
            summary=json.dumps(dict(kind=POLICY + ':extend', archive_id=archive_id, extends_import_id=receipt,
                                    source_document_id=decision['document_id'], rows=len(rows), added=len(new),
                                    credit_policy=OWNER_ATTRIBUTION_POLICY, review_status='provisional',
                                    model_calls=0)))).scalar_one()
    proof = dict(policy=POLICY, source_document_id=decision['document_id'], rule='bracketed-time-bare-start')
    s.execute(text('''INSERT INTO catalog_changes(import_id,entity_type,entity_id,action,before_data,after_data,provenance)
        SELECT :r,x.t,x.i,x.act,x.before,x.after,x.proof FROM jsonb_to_recordset(CAST(:changes AS jsonb))
          x(t text,i integer,act text,before jsonb,after jsonb,proof jsonb)'''),
        dict(r=new_receipt, changes=json.dumps([dict(t=t, i=i, act=act, before=old, after=data, proof=proof)
                                                for t, i, act, data, old in changes], default=str, ensure_ascii=False)))
    s.commit()
    return len(new)


def apply(args):
    decisions = load_decisions(Path(args.decisions))
    summary = dict(streams=len(decisions), stored=0, rows=0, linked=0, no_setlist=0, rejected=0, skipped=0)
    rejected = []
    with catalog_runtime_session() as s:
        identity = verify_catalog_identity(s)
        for archive_id, decision in sorted(decisions.items()):
            archive = s.execute(text("""SELECT l.id,l.version,l.setlist_state,v.platform_video_id,v.duration_seconds,
                    v.source_account_id FROM live_archives l JOIN videos v ON v.id=l.video_id
                WHERE l.id=:a AND l.archived_at IS NULL FOR UPDATE OF l"""), {'a': archive_id}).first()
            if args.extend and archive and archive.setlist_state == 'partial':
                try:
                    added = extend(s, identity, archive, decision, args.apply)
                except ValueError as exc:
                    summary['rejected'] += 1
                    rejected.append((archive_id, str(exc)))
                    continue
                summary['extended' if added else 'skipped'] = summary.get('extended' if added else 'skipped', 0) + 1
                summary['rows'] += added
                continue
            if not archive or archive.setlist_state != 'unprocessed' or s.execute(
                    text('SELECT 1 FROM performances WHERE archive_id=:a'), {'a': archive_id}).first():
                summary['skipped'] += 1
                continue
            try:
                rows = verify(decision, latest_candidates(s, archive_id), archive.duration_seconds)
            except ValueError as exc:
                summary['rejected'] += 1
                rejected.append((archive_id, str(exc)))
                continue
            if not rows:
                summary['no_setlist'] += 1
                continue
            summary['stored'] += 1
            summary['rows'] += len(rows)
            songs = song_match_keys.link_song_ids(s, [(r['title'], r['original_artist']) for r in rows])
            summary['linked'] += sum(1 for song in songs if song)
            if not args.apply:
                continue
            owners = s.execute(text("""SELECT e.artist_id FROM artist_external_accounts e JOIN artists a ON a.id=e.artist_id
                WHERE e.account_id=:account AND e.relationship='owner' AND a.archived_at IS NULL"""),
                {'account': archive.source_account_id}).scalars().all()
            singer = owners[0] if len(owners) == 1 else None
            document = decision['document_id']
            before = s.execute(text('SELECT to_jsonb(live_archives) FROM live_archives WHERE id=:a'),
                               {'a': archive_id}).scalar_one()
            updated = s.execute(text("""UPDATE live_archives SET setlist_state='partial' WHERE id=:a AND version=:v
                AND setlist_state='unprocessed' RETURNING to_jsonb(live_archives)"""),
                {'a': archive_id, 'v': archive.version}).scalar_one()
            changes = [('live_archives', archive_id, 'update', updated, before)]
            # One statement per table for the whole setlist (few round trips to the remote DB).
            entries = [dict(ordinal=ordinal, seconds=row['start_seconds'], title=row['title'],
                            artist=row['original_artist'], stamp=row['timestamp'], song=song)
                       for ordinal, (row, song) in enumerate(zip(rows, songs, strict=True), 1)]
            performances = s.execute(text('''INSERT INTO performances(archive_id,ordinal,start_seconds,raw_title,raw_artist,
                    raw_timestamp,source_document_id,song_id)
                SELECT :archive,x.ordinal,x.seconds,x.title,x.artist,x.stamp,:document,x.song
                FROM jsonb_to_recordset(CAST(:entries AS jsonb))
                  x(ordinal integer,seconds integer,title text,artist text,stamp text,song integer)
                ORDER BY x.ordinal
                RETURNING id,to_jsonb(performances) data'''),
                dict(archive=archive_id, document=document, entries=json.dumps(entries, ensure_ascii=False))).all()
            if len(performances) != len(entries):
                raise RuntimeError(f'Performance insert count mismatch: {archive_id}')
            changes += [('performances', p.id, 'create', p.data, None) for p in performances]
            if singer is not None:
                credits = s.execute(text('''INSERT INTO performance_artists(performance_id,artist_id,role,position)
                    SELECT p,:a,'lead',0 FROM unnest(CAST(:ids AS integer[])) p
                    RETURNING id,to_jsonb(performance_artists) data'''),
                    dict(a=singer, ids=[p.id for p in performances])).all()
                changes += [('performance_artists', c.id, 'create', c.data, None) for c in credits]
            body = dict(policy=POLICY, archive_id=archive_id, decision=decision)
            raw = json.dumps(body, sort_keys=True, ensure_ascii=False)
            receipt = s.execute(text('''INSERT INTO catalog_imports(operation_id,catalog_instance_id,manifest_hash,source_kind,
                result_mapping,result_summary) VALUES (:op,:instance,:hash,'manual',CAST(:mapping AS jsonb),CAST(:summary AS jsonb))
                RETURNING id'''), dict(op=str(uuid.uuid5(uuid.NAMESPACE_URL, f'{identity}:{POLICY}:{archive_id}')),
                    instance=identity, hash=hashlib.sha256(raw.encode()).hexdigest(),
                    mapping=json.dumps([dict(entity_type=t, id=i) for t, i, _, _, _ in changes]),
                    summary=json.dumps(dict(kind=POLICY, archive_id=archive_id, source_document_id=document,
                                            rows=len(rows), credit_policy=OWNER_ATTRIBUTION_POLICY,
                                            review_status='provisional', model_calls=0)))).scalar_one()
            proof = dict(policy=POLICY, source_document_id=document)
            s.execute(text('''INSERT INTO catalog_changes(import_id,entity_type,entity_id,action,before_data,after_data,provenance)
                SELECT :r,x.t,x.i,x.act,x.before,x.after,x.proof
                FROM jsonb_to_recordset(CAST(:changes AS jsonb))
                  x(t text,i integer,act text,before jsonb,after jsonb,proof jsonb)'''),
                dict(r=receipt, changes=json.dumps([dict(t=t, i=i, act=act, before=old, after=data, proof=proof)
                                                    for t, i, act, data, old in changes], default=str, ensure_ascii=False)))
            s.commit()
        if not args.apply:
            s.rollback()
    print(json.dumps(dict(mode='applied' if args.apply else 'dry-run', **summary), ensure_ascii=False))
    for item in rejected:
        print(json.dumps(item, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('export')
    p.add_argument('--artist', nargs='*', default=[], help='artist names (none = every artist)')
    p.add_argument('--skip-artist', nargs='*', default=[])
    p.add_argument('--sample', type=int)
    p.add_argument('--out', required=True)
    p = sub.add_parser('score')
    p.add_argument('--decisions', required=True)
    p = sub.add_parser('check')
    p.add_argument('--batch', required=True)
    p.add_argument('--decision', required=True)
    p = sub.add_parser('apply')
    p.add_argument('--decisions', required=True)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--extend', action='store_true',
                   help='add missing songs to setlists this tool stored earlier (kept rows are renumbered)')
    args = parser.parse_args()
    dict(export=export, score=score, check=check, apply=apply)[args.command](args)
