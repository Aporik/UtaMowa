"""Hide live archives whose YouTube video cannot be played in the site's embedded player.

--fetch saves videos.list(part=status,contentDetails) for every visible live-archive video. A video
is blocked when YouTube does not return it (deleted or private), reports it private, disallows
embedding, blocks it in KR (regionRestriction), or marks it age-restricted (embeds cannot play those).
--apply archives those live_archives rows (soft hide; setlist rows are kept) and sets
videos.availability='private' when YouTube said private, with catalog_imports/catalog_changes
receipts. Rows changed since the fetch are skipped. Members-only videos are reported as public by the
API and are not detected.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys
import uuid

import httpx
import psycopg
from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.config import settings
from import_legacy_setlists import NAMESPACE, ROOT, connection_url, digest


SNAPSHOT = ROOT / "db-migration/reports/archive-video-playback-youtube.json"
VERSION = "archive-video-playback-v1"
API = "https://www.googleapis.com/youtube/v3/videos"
REGION = "KR"


def targets(conn):
    identity = conn.execute("SELECT id,schema_version FROM catalog_instance").fetchone()
    if not identity or identity[1] != settings.catalog_schema_version:
        raise ValueError("Unexpected catalog identity")
    rows = conn.execute("""SELECT DISTINCT v.platform_video_id FROM live_archives l
        JOIN videos v ON v.id=l.video_id AND v.archived_at IS NULL AND v.platform='youtube'
        WHERE l.archived_at IS NULL ORDER BY 1""").fetchall()
    return str(identity[0]), [row[0] for row in rows]


def blocked_reason(item):
    if item is None:
        return "missing"
    status, details = item.get("status", {}), item.get("contentDetails", {})
    if status.get("privacyStatus") == "private":
        return "private"
    if status.get("embeddable") is False:
        return "not_embeddable"
    region = details.get("regionRestriction") or {}
    if REGION in region.get("blocked", []) or ("allowed" in region and REGION not in region["allowed"]):
        return "region_blocked"
    if (details.get("contentRating") or {}).get("ytRating") == "ytAgeRestricted":
        return "age_restricted"
    return None


async def fetch(keys, catalog_id):
    if not settings.youtube_api_key:
        raise ValueError("YOUTUBE_API_KEY is not configured")
    blocked = {}
    async with httpx.AsyncClient(timeout=30) as client:
        for start in range(0, len(keys), 50):
            ids = keys[start:start + 50]
            response = await client.get(API, params={
                "part": "status,contentDetails", "id": ",".join(ids),
                "fields": "items(id,status(privacyStatus,embeddable),contentDetails(regionRestriction,contentRating/ytRating))",
                "key": settings.youtube_api_key})
            if response.status_code != 200:
                raise RuntimeError(f"YouTube videos.list failed: HTTP {response.status_code}; completed {start} IDs")
            returned = {item["id"]: item for item in response.json().get("items", [])}
            if set(returned) - set(ids):
                raise ValueError("YouTube returned an unrequested video")
            for key in ids:
                reason = blocked_reason(returned.get(key))
                if reason:
                    blocked[key] = reason
            if start % 2500 == 0:
                print(json.dumps({"fetched": min(start + 50, len(keys)), "total": len(keys), "blocked": len(blocked)}), flush=True)
            await asyncio.sleep(0.1)
    snapshot = {"version": VERSION, "catalog_id": catalog_id, "region": REGION, "requested_ids": keys, "blocked": blocked}
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return snapshot


def apply_batch(conn, catalog_id, index, entries):
    """entries: [{video_key, reason}] -> archive live_archives, mark private videos."""
    operation_id = uuid.uuid5(NAMESPACE, catalog_id + ":" + VERSION + ":" + str(index))
    manifest_hash = digest({"version": VERSION, "catalog_id": catalog_id, "index": index, "entries": entries})
    reasons = {entry["video_key"]: entry["reason"] for entry in entries}
    with conn.transaction():
        conn.execute("SET LOCAL search_path=public")
        conn.execute("SET LOCAL statement_timeout='120s'")
        conn.execute("SET LOCAL lock_timeout='10s'")
        receipt = conn.execute("SELECT manifest_hash FROM catalog_imports WHERE operation_id=%s", (operation_id,)).fetchone()
        if receipt:
            if receipt[0] != manifest_hash:
                raise ValueError("Playback receipt manifest changed")
            return "already_committed", 0, 0
        archives = conn.execute("""SELECT l.id,v.platform_video_id,to_jsonb(l) FROM live_archives l
            JOIN videos v ON v.id=l.video_id AND v.archived_at IS NULL
            WHERE v.platform='youtube' AND v.platform_video_id=ANY(%s) AND l.archived_at IS NULL
            ORDER BY l.id FOR UPDATE OF l""", (list(reasons),)).fetchall()
        changes = []
        for archive_id, key, before in archives:
            after = conn.execute("""UPDATE live_archives SET archived_at=now() WHERE id=%s AND archived_at IS NULL
                RETURNING to_jsonb(live_archives)""", (archive_id,)).fetchone()[0]
            changes.append({"entity_type": "live_archives", "entity_id": archive_id, "before_data": before,
                            "after_data": after, "provenance": {"source": "youtube_videos_list_playback",
                                                                "video_id": key, "reason": reasons[key]}})
        private = [key for key, reason in reasons.items() if reason == "private"]
        for video_id, key, before in conn.execute("""SELECT id,platform_video_id,to_jsonb(videos) FROM videos
                WHERE platform='youtube' AND platform_video_id=ANY(%s) AND archived_at IS NULL
                  AND availability IN ('public','unlisted','unknown') FOR UPDATE""", (private,)).fetchall():
            after = conn.execute("UPDATE videos SET availability='private' WHERE id=%s RETURNING to_jsonb(videos)",
                                 (video_id,)).fetchone()[0]
            changes.append({"entity_type": "videos", "entity_id": video_id, "before_data": before, "after_data": after,
                            "provenance": {"source": "youtube_videos_list_playback", "video_id": key, "reason": "private"}})
        if not changes:
            return "nothing_to_change", 0, 0
        import_id = conn.execute("""INSERT INTO catalog_imports
            (operation_id,catalog_instance_id,manifest_hash,source_kind,result_mapping,result_summary)
            VALUES (%s,%s,%s,'correction',%s,%s) RETURNING id""",
            (operation_id, catalog_id, manifest_hash,
             Jsonb([{"entity_type": c["entity_type"], "id": c["entity_id"], "video_id": c["provenance"]["video_id"]}
                    for c in changes]),
             Jsonb({"kind": VERSION, "region": REGION, "changes": len(changes)}))).fetchone()[0]
        conn.execute("""INSERT INTO catalog_changes
            (import_id,entity_type,entity_id,action,before_data,after_data,provenance)
            SELECT %s,entity_type,entity_id,'update',before_data,after_data,provenance
            FROM jsonb_to_recordset(%s::jsonb)
              x(entity_type text,entity_id integer,before_data jsonb,after_data jsonb,provenance jsonb)""",
            (import_id, Jsonb(changes)))
    archived = sum(1 for c in changes if c["entity_type"] == "live_archives")
    return "committed", archived, len(changes) - archived


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.fetch and args.apply:
        parser.error("Run --fetch and --apply separately")
    with psycopg.connect(connection_url(), connect_timeout=10, autocommit=True, prepare_threshold=None) as conn:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")
            catalog_id, keys = targets(conn)
        print(json.dumps({"visible_archive_videos": len(keys), "planned_api_calls": (len(keys) + 49) // 50}), flush=True)
        if args.fetch:
            snapshot = asyncio.run(fetch(keys, catalog_id))
        else:
            if not SNAPSHOT.exists():
                raise ValueError("Fetch snapshot first with --fetch")
            snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        if snapshot["version"] != VERSION or snapshot["catalog_id"] != catalog_id:
            raise ValueError("Snapshot belongs to another catalog")
        current = set(keys)
        entries = [{"video_key": key, "reason": reason} for key, reason in sorted(snapshot["blocked"].items()) if key in current]
        counts = {}
        for entry in entries:
            counts[entry["reason"]] = counts.get(entry["reason"], 0) + 1
        print(json.dumps({"blocked_still_visible": len(entries), **counts}), flush=True)
        if not args.apply:
            return
        archived = videos = 0
        for index in range(0, len(entries), 50):
            status, a, v = apply_batch(conn, catalog_id, index // 50, entries[index:index + 50])
            archived += a
            videos += v
            print(json.dumps({"batch": index // 50, "status": status, "archives": a, "videos": v}), flush=True)
        print(json.dumps({"archives_hidden": archived, "videos_marked_private": videos}), flush=True)


if __name__ == "__main__":
    main()
