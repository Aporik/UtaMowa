"""Fetch YouTube privacy status for catalog videos still marked 'unknown', then apply it.

Setlist migration stored archive videos as availability='unknown' (never checked). --fetch saves
videos.list(part=status) responses locally; --apply writes only rows that are still 'unknown', with
catalog_imports/catalog_changes receipts. Videos YouTube does not return (private or deleted; the API
cannot tell which) stay 'unknown'. Members-only videos are reported as 'public' by the API.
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


SNAPSHOT = ROOT / "db-migration/reports/catalog-video-availability-youtube.json"
VERSION = "catalog-youtube-availability-v1"
API = "https://www.googleapis.com/youtube/v3/videos"
STATUSES = ("public", "unlisted", "private")


def targets(conn):
    identity = conn.execute("SELECT id,schema_version FROM catalog_instance").fetchone()
    if not identity or identity[1] != settings.catalog_schema_version:
        raise ValueError("Unexpected catalog identity")
    rows = conn.execute("""SELECT v.id,v.platform_video_id FROM videos v
        WHERE v.platform='youtube' AND v.availability='unknown' AND v.archived_at IS NULL
        ORDER BY v.platform_video_id""").fetchall()
    return str(identity[0]), rows


async def fetch(rows, catalog_id):
    if not settings.youtube_api_key:
        raise ValueError("YOUTUBE_API_KEY is not configured")
    found, missing = {}, []
    async with httpx.AsyncClient(timeout=30) as client:
        for start in range(0, len(rows), 50):
            ids = [row[1] for row in rows[start:start + 50]]
            response = await client.get(API, params={"part": "status", "id": ",".join(ids),
                                                     "fields": "items(id,status/privacyStatus)",
                                                     "key": settings.youtube_api_key})
            if response.status_code != 200:
                raise RuntimeError(f"YouTube videos.list failed: HTTP {response.status_code}; completed {start} IDs")
            returned = {item["id"]: item for item in response.json().get("items", [])}
            if set(returned) - set(ids):
                raise ValueError("YouTube returned an unrequested video")
            for key in ids:
                status = (returned.get(key) or {}).get("status", {}).get("privacyStatus")
                if status in STATUSES:
                    found[key] = status
                else:
                    missing.append(key)
            print(json.dumps({"fetched": min(start + 50, len(rows)), "total": len(rows),
                              "found": len(found), "missing": len(missing)}), flush=True)
            await asyncio.sleep(0.2)
    snapshot = {"version": VERSION, "catalog_id": catalog_id, "requested_ids": [row[1] for row in rows],
                "statuses": found, "missing": missing}
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return snapshot


def apply_batch(conn, catalog_id: str, index: int, entries: list[dict]) -> tuple[str, int]:
    operation_id = uuid.uuid5(NAMESPACE, catalog_id + ":" + VERSION + ":" + str(index))
    manifest_hash = digest({"version": VERSION, "catalog_id": catalog_id, "index": index, "entries": entries})
    with conn.transaction():
        conn.execute("SET LOCAL search_path=public")
        conn.execute("SET LOCAL statement_timeout='120s'")
        conn.execute("SET LOCAL lock_timeout='10s'")
        receipt = conn.execute("SELECT manifest_hash FROM catalog_imports WHERE operation_id=%s",
                               (operation_id,)).fetchone()
        if receipt:
            if receipt[0] != manifest_hash:
                raise ValueError("Availability receipt manifest changed")
            return "already_committed", 0
        before = conn.execute("""SELECT id,platform_video_id,availability,to_jsonb(videos)
            FROM videos WHERE id=ANY(%s) FOR UPDATE""", ([entry["id"] for entry in entries],)).fetchall()
        if len(before) != len(entries):
            raise ValueError("Target video disappeared")
        by_id = {entry["id"]: entry for entry in entries}
        if any(key != by_id[video_id]["video_key"] or availability != "unknown"
               for video_id, key, availability, _ in before):
            raise ValueError("Target availability or identity changed")
        changed = conn.execute("""UPDATE videos v SET availability=x.availability
            FROM jsonb_to_recordset(%s::jsonb) x(id integer,availability text)
            WHERE v.id=x.id AND v.availability='unknown'
            RETURNING v.id,to_jsonb(v)""", (Jsonb(entries),)).fetchall()
        if len(changed) != len(entries):
            raise ValueError("Availability update count mismatch")
        old = {video_id: data for video_id, _, _, data in before}
        import_id = conn.execute("""INSERT INTO catalog_imports
            (operation_id,catalog_instance_id,manifest_hash,source_kind,result_mapping,result_summary)
            VALUES (%s,%s,%s,'correction',%s,%s) RETURNING id""",
            (operation_id, catalog_id, manifest_hash,
             Jsonb([{"entity_type": "videos", "video_id": by_id[video_id]["video_key"], "new_id": video_id}
                    for video_id, _ in changed]),
             Jsonb({"kind": VERSION, "updated": len(changed)}))).fetchone()[0]
        changes = [{"entity_id": video_id, "before_data": old[video_id], "after_data": after,
                    "provenance": {"source": "youtube_videos_list_status",
                                   "video_id": by_id[video_id]["video_key"]}}
                   for video_id, after in changed]
        conn.execute("""INSERT INTO catalog_changes
            (import_id,entity_type,entity_id,action,before_data,after_data,provenance)
            SELECT %s,'videos',entity_id,'update',before_data,after_data,provenance
            FROM jsonb_to_recordset(%s::jsonb)
              x(entity_id integer,before_data jsonb,after_data jsonb,provenance jsonb)""",
            (import_id, Jsonb(changes)))
    return "committed", len(changed)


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
            catalog_id, rows = targets(conn)
        print(json.dumps({"unknown": len(rows), "planned_api_calls": (len(rows) + 49) // 50}), flush=True)
        if args.fetch:
            snapshot = asyncio.run(fetch(rows, catalog_id))
        else:
            if not SNAPSHOT.exists():
                raise ValueError("Fetch snapshot first with --fetch")
            snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        if snapshot["version"] != VERSION or snapshot["catalog_id"] != catalog_id:
            raise ValueError("Snapshot belongs to another catalog")
        if set(snapshot["statuses"]) | set(snapshot["missing"]) != set(snapshot["requested_ids"]):
            raise ValueError("Incomplete snapshot")
        current = {key: video_id for video_id, key in rows}  # still 'unknown' now
        safe = [{"id": current[key], "video_key": key, "availability": status}
                for key, status in sorted(snapshot["statuses"].items()) if key in current]
        counts = {status: sum(1 for entry in safe if entry["availability"] == status) for status in STATUSES}
        print(json.dumps({"safe_remaining": len(safe), **counts, "missing": len(snapshot["missing"])}), flush=True)
        if not args.apply:
            return
        applied = 0
        for index in range(0, len(safe), 50):
            status, count = apply_batch(conn, catalog_id, index // 50, safe[index:index + 50])
            applied += count
            print(json.dumps({"batch": index // 50, "status": status, "updated": count}), flush=True)
        print(json.dumps({"updated_total": applied, "missing_left_unknown": len(snapshot["missing"])}), flush=True)


if __name__ == "__main__":
    main()
